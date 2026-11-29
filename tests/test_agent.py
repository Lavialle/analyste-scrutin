from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors, types

from analyste_scrutin.agent.agent import MAX_TOURS, Agent, mode_redaction

FAITS = {
    "scrutin": {"uid": "S1", "date": "2025-04-30", "titre": "article 4", "sort": "adopté"},
    "cas": [{"type": "fronde_collective", "groupe": "RN", "elements": ["16 dissidents"]}],
}


def appel(nom: str, **args: Any) -> types.GenerateContentResponse:
    part = types.Part.from_function_call(name=nom, args=args)
    contenu = types.Content(role="model", parts=[part])
    return types.GenerateContentResponse(candidates=[types.Candidate(content=contenu)])


def texte(t: str) -> types.GenerateContentResponse:
    contenu = types.Content(role="model", parts=[types.Part.from_text(text=t)])
    return types.GenerateContentResponse(candidates=[types.Candidate(content=contenu)])


class FauxGemini:
    """Rejoue des réponses écrites à l'avance : aucun appel payant dans les tests."""

    def __init__(self, reponses: list[types.GenerateContentResponse]) -> None:
        self.reponses = reponses
        self.requetes: list[dict[str, Any]] = []
        self.models = SimpleNamespace(generate_content=self.generate_content)

    def generate_content(self, model: str, contents: Any, config: Any) -> Any:
        self.requetes.append(
            {
                "contents": list(contents) if isinstance(contents, list) else contents,
                "config": config,
            }
        )
        return self.reponses.pop(0)


class FauxOutils:
    def surprises(self, scrutin_uid: str, n: int = 10) -> dict[str, Any]:
        return {"votes_les_plus_surprenants": [{"groupe_ref": "G1", "surprise": 6.3}]}

    def cohesion_groupe(self, groupe_ref: str, scrutin_uid: str) -> dict[str, Any]:
        return {"groupe_ref": groupe_ref, "indice_accord": 0.32}


def test_boucle_outils_puis_redaction() -> None:
    client = FauxGemini(
        [
            appel("surprises", scrutin_uid="S1"),
            appel("cohesion_groupe", groupe_ref="G1", scrutin_uid="S1"),
            appel("rediger", faits=FAITS),
            texte("Fronde collective au RN."),
        ]
    )
    analyse = Agent(FauxOutils(), client).analyser("S1")  # type: ignore[arg-type]

    assert [nom for nom, _ in analyse.appels] == ["surprises", "cohesion_groupe", "rediger"]
    assert analyse.faits == FAITS
    assert analyse.note == "Fronde collective au RN."
    # Le résultat de l'outil est renvoyé au modèle au tour suivant
    retour = client.requetes[1]["contents"][-1].parts[0].function_response
    assert retour.name == "surprises" and retour.response["votes_les_plus_surprenants"]
    # Le rédacteur ne reçoit que les faits, avec la consigne de style
    assert "fronde_collective" in client.requetes[3]["contents"]
    assert "rédacteur" in client.requetes[3]["config"].system_instruction


def test_erreurs_d_outil_renvoyees_au_modele() -> None:
    agent = Agent(FauxOutils(), FauxGemini([]))  # type: ignore[arg-type]
    assert "erreur" in agent.executer("supprimer_tout", {})
    assert "erreur" in agent.executer("surprises", {"mauvais": 1})


def test_redaction_imposee_au_dernier_tour() -> None:
    client = FauxGemini(
        [appel("surprises", scrutin_uid="S1")] * MAX_TOURS
        + [appel("rediger", faits=FAITS), texte("note")]
    )
    analyse = Agent(FauxOutils(), client).analyser("S1")  # type: ignore[arg-type]

    assert analyse.note == "note"
    assert all(r["config"].tool_config is None for r in client.requetes[:MAX_TOURS])
    impose = client.requetes[MAX_TOURS]["config"].tool_config.function_calling_config
    assert impose.mode == types.FunctionCallingConfigMode.ANY
    assert impose.allowed_function_names == ["rediger"]
    assert len(client.requetes) == MAX_TOURS + 2


def test_redaction_repli_gemini_si_endpoint_en_erreur(monkeypatch: Any) -> None:
    import analyste_scrutin.agent.agent as module
    import analyste_scrutin.redacteur.client as client_endpoint

    def panne(faits: dict[str, Any]) -> tuple[str, str]:
        raise RuntimeError("endpoint supprimé")

    monkeypatch.setattr(module, "GCP_ENDPOINT_ID", "123")
    monkeypatch.setattr(client_endpoint, "rediger_endpoint", panne)
    client = FauxGemini([texte("note de repli")])
    assert Agent(FauxOutils(), client).rediger(FAITS) == "note de repli"  # type: ignore[arg-type]


def test_consigne_selon_la_version_servie() -> None:
    from analyste_scrutin.redacteur.consignes import CONSIGNE_LORA, messages_redacteur

    base = messages_redacteur(FAITS, "base")
    assert base[0]["role"] == "system" and "rédacteur" in base[0]["content"]
    [lora] = messages_redacteur(FAITS, "lora")
    assert lora["role"] == "user" and lora["content"].startswith(CONSIGNE_LORA)


def test_analyse_reprend_apres_un_429(monkeypatch: Any) -> None:
    import analyste_scrutin.agent.agent as module

    attentes: list[float] = []
    monkeypatch.setattr(module.time, "sleep", attentes.append)
    client = FauxGemini([appel("rediger", faits=FAITS), texte("note")])
    rejoue = client.generate_content
    pannes = [errors.ClientError(429, {"error": {"message": "RESOURCE_EXHAUSTED"}})] * 2

    def instable(**requete: Any) -> Any:
        if pannes:
            raise pannes.pop()
        return rejoue(**requete)

    client.models = SimpleNamespace(generate_content=instable)
    analyse = Agent(FauxOutils(), client).analyser("S1")  # type: ignore[arg-type]

    assert analyse.note == "note"
    assert len(attentes) == 2 and attentes[0] < attentes[1]


def test_autres_erreurs_gemini_non_reessayees(monkeypatch: Any) -> None:
    import analyste_scrutin.agent.agent as module

    attentes: list[float] = []
    monkeypatch.setattr(module.time, "sleep", attentes.append)
    appels = []

    def refuse(**_: Any) -> Any:
        appels.append(1)
        raise errors.ClientError(403, {"error": {"message": "PERMISSION_DENIED"}})

    client = SimpleNamespace(models=SimpleNamespace(generate_content=refuse))
    with pytest.raises(errors.ClientError):
        Agent(FauxOutils(), client).analyser("S1")  # type: ignore[arg-type]
    assert len(appels) == 1 and attentes == []


def test_interrupteur_faits_seulement_sans_redaction() -> None:
    client = FauxGemini([appel("surprises", scrutin_uid="S1"), appel("rediger", faits=FAITS)])
    analyse = Agent(FauxOutils(), client, brouillon=False).analyser("S1")  # type: ignore[arg-type]

    assert analyse.faits == FAITS and analyse.note == ""
    assert len(client.requetes) == 2  # aucun appel au rédacteur


@pytest.mark.parametrize(
    ("valeur", "mode"), [(None, "brouillons"), ("faits", "faits"), ("off", "off"), ("oui", "off")]
)
def test_mode_redaction(monkeypatch: Any, valeur: str | None, mode: str) -> None:
    if valeur is None:
        monkeypatch.delenv("MODE_REDACTION", raising=False)
    else:
        monkeypatch.setenv("MODE_REDACTION", valeur)
    assert mode_redaction() == mode
