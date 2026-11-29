import os
import random
import time
from dataclasses import dataclass, field
from typing import Any

from google import genai
from google.genai import errors, types
from langfuse import get_client, observe

from analyste_scrutin.agent.outils import Outils
from analyste_scrutin.constants import (
    BASE_MODEL,
    GCP_ENDPOINT_ID,
    GCP_PROJECT_ID,
    GEMINI_LOCATION,
    GEMINI_ORCHESTRATOR_MODEL,
)
from analyste_scrutin.redacteur.consignes import CONSIGNE_STYLE, SCHEMA_FAITS, message_redacteur

MAX_TOURS = 6
ESSAIS = 6
MODES_REDACTION = ("brouillons", "faits", "off")

CONSIGNE_AGENT = """Tu es l'analyste de scrutin de l'Assemblée nationale. On te donne l'identifiant
d'un scrutin. Ta mission : expliquer ses votes les plus inattendus.

1. Appelle d'abord `surprises`. Un vote surprenant est une dissidence que le modèle jugeait
   improbable, ou un alignement alors qu'une dissidence était attendue.
2. Cherche le contexte avec les autres outils, seulement ce qui aide à expliquer :
   - plusieurs dissidents d'un même groupe : `cohesion_groupe` (fronde collective ?) ;
   - un vote surprenant avec une mise au point : `mises_au_point` (erreur de vote annoncée) ;
   - un dissident isolé : `historique_depute` avec `jusqu_au` = date du scrutin ;
   - la rupture se répète-t-elle sur le texte : `votes_similaires` ;
   - des groupes de blocs opposés votent ensemble : `scrutin` (alliance inhabituelle).
3. Appelle `rediger` une seule fois, avec les faits classés par cas. N'y mets que des
   informations renvoyées par les outils, avec leurs chiffres. Dans `elements`, donne toujours
   ce que le modèle attendait : p_dissidence des députés, ou dissidents attendus face aux
   dissidents observés pour le groupe.
   - `position_groupe` est la position majoritaire du groupe parmi ses votants, pas une
     consigne de vote ;
   - aucune hypothèse sur les motivations : pas de « délibéré », « politique », « stratégique ».

Au plus 5 appels d'outils avant `rediger`. Tu peux appeler plusieurs outils à la fois.
Ne parle jamais de « vrai vote » : le modèle dit ce qui était probable, pas ce qui aurait dû
se passer."""


def _declaration(
    nom: str, description: str, proprietes: dict[str, Any]
) -> types.FunctionDeclaration:
    return types.FunctionDeclaration(
        name=nom,
        description=description,
        parameters_json_schema={
            "type": "object",
            "properties": proprietes,
            "required": [k for k in proprietes if k not in {"n", "jusqu_au"}],
        },
    )


UID = {"scrutin_uid": {"type": "string", "description": "Identifiant, ex. VTANR5L17V1491"}}
DECLARATIONS = [
    _declaration(
        "surprises",
        "Votes les plus surprenants du scrutin, et dissidents observés/attendus par groupe.",
        UID | {"n": {"type": "integer", "description": "Nombre de votes (défaut 10)"}},
    ),
    _declaration("scrutin", "Titre, sort, demandeur et position de chaque groupe.", UID),
    _declaration(
        "historique_depute",
        "Groupes successifs, taux de dissidence et dernières dissidences d'un député.",
        {
            "depute_id": {"type": "string"},
            "jusqu_au": {"type": "string", "description": "Date AAAA-MM-JJ exclue"},
        },
    ),
    _declaration("mises_au_point", "Votes déclarés erronés après coup sur ce scrutin.", UID),
    _declaration(
        "votes_similaires",
        "Autres scrutins du même texte, et récidive des dissidents surprenants.",
        UID | {"n": {"type": "integer"}},
    ),
    _declaration(
        "cohesion_groupe",
        "Indice d'accord du groupe sur ce scrutin face à sa moyenne sur 90 jours.",
        {"groupe_ref": {"type": "string"}} | UID,
    ),
    types.FunctionDeclaration(
        name="rediger",
        description="Transmet les faits réunis au rédacteur, qui écrit la note finale.",
        parameters_json_schema={
            "type": "object",
            "properties": {"faits": SCHEMA_FAITS},
            "required": ["faits"],
        },
    ),
]
OUTILS_LECTURE = [d.name for d in DECLARATIONS if d.name != "rediger"]


@dataclass
class Analyse:
    scrutin_uid: str
    note: str
    faits: dict[str, Any] | None
    appels: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    trace_id: str | None = None


def client_gemini() -> Any:
    return genai.Client(vertexai=True, project=GCP_PROJECT_ID, location=GEMINI_LOCATION)


def generer_contenu(client: Any, **requete: Any) -> types.GenerateContentResponse:
    # 429 (quota par minute ou capacité partagée de la région global) : attente croissante
    for essai in range(ESSAIS):
        try:
            reponse: types.GenerateContentResponse = client.models.generate_content(**requete)
            return reponse
        except errors.ClientError as e:
            if e.code != 429 or essai == ESSAIS - 1:
                raise
            time.sleep(min(90, 10 * 2**essai) + random.random() * 5)
    raise AssertionError("inatteignable")


def mode_redaction() -> str:
    # Interrupteur : une valeur inconnue coupe tout plutôt que de laisser passer des brouillons
    mode = os.getenv("MODE_REDACTION", "brouillons")
    return mode if mode in MODES_REDACTION else "off"


class Agent:
    def __init__(self, outils: Outils, client: Any | None = None, brouillon: bool = True) -> None:
        self.outils = outils
        self.client = client or client_gemini()
        self.brouillon = brouillon

    @observe(name="gemini", as_type="generation")
    def _gemini(
        self, contenus: list[types.Content], config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse:
        reponse = generer_contenu(
            self.client, model=GEMINI_ORCHESTRATOR_MODEL, contents=contenus, config=config
        )
        usage = reponse.usage_metadata
        get_client().update_current_generation(
            model=GEMINI_ORCHESTRATOR_MODEL,
            usage_details={
                "input": usage.prompt_token_count or 0,
                "output": usage.candidates_token_count or 0,
            }
            if usage
            else None,
        )
        return reponse

    def executer(self, nom: str, args: dict[str, Any]) -> dict[str, Any]:
        if nom not in OUTILS_LECTURE:
            return {"erreur": f"outil inconnu : {nom}"}
        try:
            resultat: dict[str, Any] = observe(name=nom, as_type="tool")(getattr(self.outils, nom))(
                **args
            )
        except TypeError as e:
            # Mauvais arguments : on renvoie l'erreur au modèle pour qu'il se corrige
            return {"erreur": str(e)}
        return resultat

    @observe(name="rediger", as_type="generation")
    def rediger(self, faits: dict[str, Any]) -> str:
        if GCP_ENDPOINT_ID:
            from analyste_scrutin.redacteur.client import rediger_endpoint

            try:
                note, version = rediger_endpoint(faits)
                get_client().update_current_generation(
                    model=f"{BASE_MODEL}-{version}", metadata={"redacteur": f"endpoint_{version}"}
                )
                return note
            except Exception as e:  # endpoint absent ou en erreur : repli de la spec
                get_client().update_current_generation(
                    level="WARNING", status_message=f"endpoint indisponible : {e}"[:500]
                )
        # Repli de la spec : Gemini Flash avec la consigne de style
        reponse = generer_contenu(
            self.client,
            model=GEMINI_ORCHESTRATOR_MODEL,
            contents=message_redacteur(faits),
            config=types.GenerateContentConfig(
                system_instruction=CONSIGNE_STYLE,
                thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.MINIMAL),
            ),
        )
        get_client().update_current_generation(
            model=GEMINI_ORCHESTRATOR_MODEL, metadata={"redacteur": "repli_gemini"}
        )
        return str(reponse.text)

    def _config(self, forcer_redaction: bool) -> types.GenerateContentConfig:
        appel = types.FunctionCallingConfig(
            mode=types.FunctionCallingConfigMode.ANY,
            allowed_function_names=["rediger"],
        )
        return types.GenerateContentConfig(
            system_instruction=CONSIGNE_AGENT,
            tools=[types.Tool(function_declarations=DECLARATIONS)],
            tool_config=types.ToolConfig(function_calling_config=appel)
            if forcer_redaction
            else None,
            # Température par défaut (recommandée pour Gemini 3) ; réflexion facturée en sortie
            thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
        )

    @observe(name="analyste_scrutin", as_type="agent")
    def analyser(self, scrutin_uid: str) -> Analyse:
        analyse = Analyse(
            scrutin_uid, note="", faits=None, trace_id=get_client().get_current_trace_id()
        )
        contenus = [
            types.Content(
                role="user", parts=[types.Part.from_text(text=f"Scrutin : {scrutin_uid}")]
            )
        ]
        for tour in range(MAX_TOURS + 1):
            # Dernier tour : rédaction imposée, le nombre d'appels payants reste borné
            reponse = self._gemini(contenus, self._config(forcer_redaction=tour == MAX_TOURS))
            appels = reponse.function_calls or []
            if not appels:
                analyse.note = str(reponse.text or "")
                break
            contenus.append(reponse.candidates[0].content)  # type: ignore[index, arg-type]
            retours = []
            for appel in appels:
                nom, args = str(appel.name), dict(appel.args or {})
                analyse.appels.append((nom, args))
                if nom == "rediger":
                    analyse.faits = args.get("faits")
                    if self.brouillon:
                        analyse.note = self.rediger(analyse.faits or {})
                    return analyse
                retours.append(
                    types.Part.from_function_response(name=nom, response=self.executer(nom, args))
                )
            contenus.append(types.Content(role="user", parts=retours))
        return analyse


def envoyer_pouce(trace_id: str, pouce_leve: bool, commentaire: str | None = None) -> None:
    get_client().create_score(
        trace_id=trace_id,
        name="pouce",
        value=1.0 if pouce_leve else 0.0,
        data_type="BOOLEAN",
        comment=commentaire,
    )
    get_client().flush()


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Analyse d'un scrutin par l'agent (appels Gemini)")
    parser.add_argument("scrutin_uid")
    parser.add_argument("--donnees", type=Path, default=Path("data"))
    args = parser.parse_args()
    resultat = Agent(Outils(args.donnees)).analyser(args.scrutin_uid)
    get_client().flush()
    print(json.dumps(resultat.appels, ensure_ascii=False, indent=1))
    print(f"\n{resultat.note}\n\ntrace Langfuse : {resultat.trace_id}")
