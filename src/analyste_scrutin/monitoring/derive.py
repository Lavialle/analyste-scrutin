import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd
from evidently import DataDefinition, Dataset, Report
from evidently.presets import DataDriftPreset

from analyste_scrutin.data.features import CATEGORIELLES, NUMERIQUES

SCORES = ["p_dissidence", "surprise"]
TAILLE_ECHANTILLON = 30_000


def fenetres(
    df: pd.DataFrame, jours_courant: int, jours_reference: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    fin = df["date_scrutin"].max()
    debut_courant = fin - pd.Timedelta(days=jours_courant)
    debut_reference = debut_courant - pd.Timedelta(days=jours_reference)
    courant = df[df["date_scrutin"] > debut_courant]
    reference = df[(df["date_scrutin"] > debut_reference) & (df["date_scrutin"] <= debut_courant)]
    return reference, courant


def echantillon(df: pd.DataFrame) -> pd.DataFrame:
    return df.sample(min(len(df), TAILLE_ECHANTILLON), random_state=0)


def resume(snapshot: Any) -> dict[str, Any]:
    colonnes = {}
    part = None
    for m in snapshot.dict()["metrics"]:
        config = m["config"]
        if config["type"].endswith("DriftedColumnsCount"):
            part = float(m["value"]["share"])
        elif config["type"].endswith("ValueDrift"):
            valeur, seuil = float(m["value"]), config["threshold"]
            # Méthode en p-value : dérive si p < seuil ; en distance : dérive si d >= seuil
            derive = valeur < seuil if "p_value" in config["method"] else valeur >= seuil
            colonnes[config["column"]] = {
                "methode": config["method"],
                "valeur": valeur,
                "seuil": seuil,
                "derive": derive,
            }
    return {"part_colonnes_en_derive": part, "colonnes": colonnes}


def rapport_derive(reference: pd.DataFrame, courant: pd.DataFrame) -> tuple[Any, dict[str, Any]]:
    definition = DataDefinition(
        numerical_columns=[*NUMERIQUES, *SCORES], categorical_columns=CATEGORIELLES
    )
    colonnes = [*NUMERIQUES, *SCORES, *CATEGORIELLES]
    snapshot = Report([DataDriftPreset()]).run(
        Dataset.from_pandas(echantillon(courant[colonnes]), data_definition=definition),
        Dataset.from_pandas(echantillon(reference[colonnes]), data_definition=definition),
    )
    return snapshot, resume(snapshot)


def main(
    variables: Path, surprises: Path, sortie: Path, jours_courant: int, jours_reference: int
) -> None:
    scores = pd.read_parquet(surprises, columns=["scrutin_uid", "depute_id", *SCORES])
    df = pd.read_parquet(variables).merge(scores, on=["scrutin_uid", "depute_id"])
    reference, courant = fenetres(df, jours_courant, jours_reference)
    snapshot, synthese = rapport_derive(reference, courant)
    synthese["reference"] = [
        str(reference["date_scrutin"].min().date()),
        str(reference["date_scrutin"].max().date()),
    ]
    synthese["courant"] = [
        str(courant["date_scrutin"].min().date()),
        str(courant["date_scrutin"].max().date()),
    ]

    sortie.mkdir(parents=True, exist_ok=True)
    snapshot.save_html(str(sortie / "derive.html"))
    (sortie / "derive.json").write_text(json.dumps(synthese, indent=2, ensure_ascii=False))

    print(f"référence {synthese['reference']}, courant {synthese['courant']}")
    print(f"part des colonnes en dérive : {synthese['part_colonnes_en_derive']:.2f}")
    for nom, c in synthese["colonnes"].items():
        if c["derive"] or nom in SCORES:
            marque = "DÉRIVE" if c["derive"] else ""
            print(f"  {nom:<36} {c['methode']:<28} {c['valeur']:.3f} {marque}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Rapport Evidently : dérive des variables et scores"
    )
    parser.add_argument("--variables", type=Path, default=Path("data/processed/variables.parquet"))
    parser.add_argument("--surprises", type=Path, default=Path("data/processed/surprises.parquet"))
    parser.add_argument("--sortie", type=Path, default=Path("artefacts/monitoring"))
    parser.add_argument("--jours-courant", type=int, default=90)
    parser.add_argument("--jours-reference", type=int, default=365)
    args = parser.parse_args()
    main(args.variables, args.surprises, args.sortie, args.jours_courant, args.jours_reference)
