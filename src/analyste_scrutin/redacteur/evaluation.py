import json
from collections.abc import Callable
from typing import Any

from analyste_scrutin.redacteur.consignes import CONSIGNE_LORA
from analyste_scrutin.redacteur.dataset import controles

VERSIONS = ["base", "lora"]
SEUIL_GARDE = 0.6

Juge = Callable[[dict[str, Any], str], dict[str, Any]]


def faits_de(exemple: dict[str, Any]) -> dict[str, Any]:
    faits: dict[str, Any] = json.loads(exemple["messages"][0]["content"][len(CONSIGNE_LORA) :])
    return faits


def noter(exemples: list[dict[str, Any]], notes: list[dict[str, Any]], juge: Juge) -> list[dict]:
    # Même juge et mêmes contrôles de forme que pour filtrer le dataset du professeur
    resultats = []
    for exemple, n in zip(exemples, notes, strict=True):
        ligne: dict[str, Any] = {"uid": exemple["uid"]}
        for version in VERSIONS:
            verdict = juge(faits_de(exemple), n[version])
            problemes = controles(n[version])
            ligne[version] = {
                "note": n[version],
                "fidele": bool(verdict.get("fidele")),
                "verdict": verdict,
                "problemes": problemes,
                "garde": bool(verdict.get("fidele")) and not problemes,
                "mots": len(n[version].split()),
                "secondes": n.get(f"secondes_{version}"),
            }
        resultats.append(ligne)
    return resultats


def synthese(resultats: list[dict[str, Any]]) -> dict[str, float]:
    metriques: dict[str, float] = {}
    for version in VERSIONS:
        lignes = [r[version] for r in resultats]
        n = len(lignes)
        metriques |= {
            f"{version}_taux_fidele": sum(x["fidele"] for x in lignes) / n,
            f"{version}_taux_forme": sum(not x["problemes"] for x in lignes) / n,
            f"{version}_taux_garde": sum(x["garde"] for x in lignes) / n,
            f"{version}_mots_moyens": sum(x["mots"] for x in lignes) / n,
        }
    metriques["n_eval"] = float(len(resultats))
    return metriques


def barriere_2(metriques: dict[str, float], seuil: float = SEUIL_GARDE) -> bool:
    # Le LoRA doit battre la base (même entrée, même juge) et atteindre un plancher absolu
    return (
        metriques["lora_taux_garde"] > metriques["base_taux_garde"]
        and metriques["lora_taux_garde"] >= seuil
    )
