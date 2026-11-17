"""Mini-base AN synthétique (4 scrutins, 3 députés) pour les tests des outils et des faits."""

from pathlib import Path

import numpy as np
import pandas as pd

RN, EPR = "PO845401", "PO845407"
TEXTE = "du projet de loi de simplification (première lecture)."


def creer(tmp_path: Path) -> Path:
    (tmp_path / "an").mkdir()
    (tmp_path / "processed").mkdir()
    dates = pd.to_datetime(["2025-01-10", "2025-03-01", "2025-03-02", "2025-03-03"])
    pd.DataFrame(
        {
            "scrutin_uid": ["S0", "S1", "S2", "S3"],
            "legislature": 17,
            "numero": [1, 2, 3, 4],
            "date_scrutin": dates,
            "titre": [
                "la motion de censure.",
                f"l'article 1 {TEXTE}",
                f"l'amendement n° 5 à l'article 2 {TEXTE}",
                f"l'ensemble {TEXTE}",
            ],
            "dossier_ref": None,
            "libelle_type_vote": "scrutin public ordinaire",
            "sort_code": "adopté",
            "demandeur": None,
            "pour": "3",
            "contre": "1",
            "abstentions": "0",
        }
    ).to_parquet(tmp_path / "an/scrutins.parquet")
    pd.DataFrame(
        {"id": ["A", "B", "C"], "civ": "M.", "prenom": ["Ana", "Ben", "Cid"], "nom": "X"}
    ).to_parquet(tmp_path / "an/deputes.parquet")
    pd.DataFrame(
        {
            "mandat_uid": ["M1", "M2", "M3"],
            "depute_id": ["A", "B", "C"],
            "groupe_ref": [RN, RN, EPR],
            "legislature": 17,
            "date_debut": pd.Timestamp("2024-07-19"),
            "date_fin": pd.NaT,
        }
    ).to_parquet(tmp_path / "an/mandats_groupe.parquet")
    pd.DataFrame(
        {
            "scrutin_uid": ["S3"],
            "acteur_ref": ["B"],
            "mandat_ref": ["M2"],
            "position": ["contre"],
            "dysfonctionnement": False,
            "legislature": 17,
        }
    ).to_parquet(tmp_path / "an/mises_au_point.parquet")

    # A rompt avec RN sur S1 et S3 ; B rompt sur S3 (mise au point) ; C (EPR) toujours aligné
    lignes = []
    for uid, d in zip(["S0", "S1", "S2", "S3"], dates, strict=True):
        for dep, grp, diss in [
            ("A", RN, uid in {"S1", "S3"}),
            ("B", RN, uid == "S3"),
            ("C", EPR, False),
        ]:
            lignes.append(
                {
                    "scrutin_uid": uid,
                    "depute_id": dep,
                    "groupe_ref": grp,
                    "date_scrutin": d,
                    "legislature": 17,
                    "vote": "pour" if diss else "contre",
                    "position_groupe": "contre",
                    "part_majoritaire": 2 / 3 if uid in {"S1"} else (1 / 3 if uid == "S3" else 1.0),
                    "exclu": False,
                    "dissident": int(diss),
                    "mise_au_point": "contre" if (uid == "S3" and dep == "B") else None,
                }
            )
    labels = pd.DataFrame(lignes)
    labels.to_parquet(tmp_path / "processed/labels.parquet")
    p = labels["depute_id"].map({"A": 0.2, "B": 0.01, "C": 0.05})
    surprises = labels.assign(
        p_dissidence=p, surprise=-np.log(np.where(labels["dissident"] == 1, p, 1 - p))
    )
    surprises["sens"] = surprises["dissident"].map({1: "dissidence", 0: "alignement"})
    surprises["rang_scrutin"] = (
        surprises.groupby("scrutin_uid")["surprise"].rank(ascending=False, method="first")
    ).astype(int)
    surprises.to_parquet(tmp_path / "processed/surprises.parquet")
    return tmp_path
