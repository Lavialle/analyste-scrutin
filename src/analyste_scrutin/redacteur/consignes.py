import json
from typing import Any

# Contrat d'entrée du rédacteur : l'agent le remplit, le professeur et le modèle LoRA le lisent
SCHEMA_FAITS: dict[str, Any] = {
    "type": "object",
    "properties": {
        "scrutin": {
            "type": "object",
            "properties": {
                "uid": {"type": "string"},
                "date": {"type": "string"},
                "titre": {"type": "string"},
                "sort": {"type": "string"},
            },
            "required": ["uid", "date", "titre", "sort"],
        },
        "cas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": [
                            "dissidence_isolee",
                            "fronde_collective",
                            "erreur_de_vote",
                            "alliance_inhabituelle",
                            "alignement_inattendu",
                        ],
                    },
                    "groupe": {"type": "string"},
                    "deputes": {"type": "array", "items": {"type": "string"}},
                    "vote": {"type": "string"},
                    "position_groupe": {"type": "string"},
                    "elements": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Faits chiffrés tirés des outils, une phrase courte chacun",
                    },
                },
                "required": ["type", "groupe", "elements"],
            },
        },
        "contexte": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["scrutin", "cas"],
}

CONSIGNE_STYLE = """Tu es le rédacteur de l'analyste de scrutin de l'Assemblée nationale.
Tu reçois un JSON de faits et tu écris une note d'analyste en français.

Format :
- une première ligne de titre, sans dièse ;
- un paragraphe par cas, dans l'ordre du JSON, qui nomme le type de cas
  (dissidence isolée, fronde collective, erreur de vote annoncée, alliance inhabituelle,
  alignement inattendu) ;
- 120 à 220 mots au total.

Règles :
- n'utilise que les faits du JSON : aucun nom, chiffre, date ou motif qui n'y figure pas ;
- ton neutre, sans jugement ni spéculation sur les intentions ;
- parle de « vote attendu » ou de « vote inattendu », jamais de « vrai vote » ;
- la position du groupe est sa position majoritaire, jamais une « consigne » ;
- aucune hypothèse sur les motivations des députés ;
- probabilités (p_dissidence) en pourcentage arrondi ; l'indice d'accord est un indice
  entre 0 et 1, jamais un pourcentage."""


def message_redacteur(faits: dict[str, Any]) -> str:
    return json.dumps(faits, ensure_ascii=False, indent=1)


# Consigne courte du modèle LoRA : le style est appris, il n'a pas besoin de la consigne complète
CONSIGNE_LORA = "Rédige la note d'analyste à partir de ces faits :\n"


def exemple_chat(faits: dict[str, Any], note: str) -> dict[str, Any]:
    return {
        "messages": [
            {"role": "user", "content": CONSIGNE_LORA + message_redacteur(faits)},
            {"role": "assistant", "content": note},
        ]
    }


def messages_redacteur(faits: dict[str, Any], version: str) -> list[dict[str, str]]:
    # Modèle de base : consigne de style complète ; modèle LoRA : la consigne courte apprise
    if version == "lora":
        return exemple_chat(faits, "")["messages"][:1]
    return [
        {"role": "system", "content": CONSIGNE_STYLE},
        {"role": "user", "content": message_redacteur(faits)},
    ]
