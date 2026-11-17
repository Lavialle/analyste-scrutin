import argparse
import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from analyste_scrutin.model.train import CIBLE, PARAMS_XGB, charger, entrainer_xgb, metriques

# Chaque semestre est noté par un modèle entraîné sur tout ce qui précède : aucune surprise
# n'est calculée par un modèle qui a vu le vote. Le 2e semestre 2022 sert seulement à entraîner.
DEBUT_NOTATION = "2023-01-01"
P_MIN = 1e-12
CLES = ["scrutin_uid", "depute_id"]
CONTEXTE = [
    "numero_scrutin",
    "vote",
    "position_groupe",
    "part_majoritaire",
    "n_votants_groupe",
    "position_officielle",
    "mise_au_point",
]


def surprise(dissident: np.ndarray, p: np.ndarray) -> np.ndarray:
    # Garde-fou numérique : la surprise reste finie même si p arrondit à 0 ou 1
    p = np.clip(p, P_MIN, 1 - P_MIN)
    return -np.log(np.where(dissident == 1, p, 1 - p))


def semestres(dates: pd.Series, debut: str) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    bornes = [*pd.date_range(debut, dates.max(), freq="6MS"), dates.max() + pd.Timedelta(days=1)]
    return list(zip(bornes[:-1], bornes[1:], strict=False))


def noter_walk_forward(
    df: pd.DataFrame, device: str, params: dict[str, Any] | None
) -> tuple[pd.DataFrame, dict[str, dict[str, float]]]:
    notes, suivi = [], {}
    for debut, fin in semestres(df["date_scrutin"], DEBUT_NOTATION):
        train = df[df["date_scrutin"] < debut]
        cible = df[(df["date_scrutin"] >= debut) & (df["date_scrutin"] < fin)]
        p = entrainer_xgb(train, device, params).predire(cible)
        notes.append(
            cible[[*CLES, "groupe_ref", "date_scrutin", "legislature", CIBLE]].assign(
                p_dissidence=p, modele_entraine_avant=debut
            )
        )
        nom = debut.strftime("%Y-%m")
        suivi[nom] = metriques(cible[CIBLE].to_numpy(), p) | {"n_votes": len(cible)}
        print(f"semestre {nom} : {len(cible):>7} votes, PR-AUC {suivi[nom]['pr_auc']:.4f}")
    return pd.concat(notes, ignore_index=True), suivi


def assembler(notes: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
    df = notes.merge(labels[[*CLES, *CONTEXTE]], on=CLES, how="left", validate="one_to_one")
    df["surprise"] = surprise(df[CIBLE].to_numpy(), df["p_dissidence"].to_numpy())
    df["sens"] = np.where(df[CIBLE] == 1, "dissidence", "alignement")
    df["rang_scrutin"] = (
        df.groupby("scrutin_uid")["surprise"].rank(ascending=False, method="first").astype(int)
    )
    return df.sort_values(["date_scrutin", "scrutin_uid", "rang_scrutin"]).reset_index(drop=True)


def main(
    variables: Path, labels: Path, sortie: Path, rapport: Path, device: str, params_path: Path
) -> None:
    params = PARAMS_XGB | json.loads(params_path.read_text()) if params_path.exists() else None
    notes, suivi = noter_walk_forward(charger(variables), device, params)
    df = assembler(notes, pd.read_parquet(labels, columns=[*CLES, *CONTEXTE]))

    sortie.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(sortie, index=False)
    rapport.parent.mkdir(parents=True, exist_ok=True)
    rapport.write_text(json.dumps({"semestres": suivi}, indent=2, ensure_ascii=False))

    print(f"\n{len(df)} votes notés, {df['scrutin_uid'].nunique()} scrutins -> {sortie}")
    print(f"surprise moyenne (= log loss) {df['surprise'].mean():.4f}")
    print(df.groupby("sens")["surprise"].describe(percentiles=[0.5, 0.99]).round(3).to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Notation walk-forward : p_dissidence et surprise")
    parser.add_argument("--variables", type=Path, default=Path("data/processed/variables.parquet"))
    parser.add_argument("--labels", type=Path, default=Path("data/processed/labels.parquet"))
    parser.add_argument("--sortie", type=Path, default=Path("data/processed/surprises.parquet"))
    parser.add_argument("--rapport", type=Path, default=Path("artefacts/surprise/notation.json"))
    parser.add_argument("--device", default=os.getenv("XGB_DEVICE", "cpu"))
    parser.add_argument("--params", type=Path, default=Path("artefacts/surprise/params.json"))
    args = parser.parse_args()
    main(args.variables, args.labels, args.sortie, args.rapport, args.device, args.params)
