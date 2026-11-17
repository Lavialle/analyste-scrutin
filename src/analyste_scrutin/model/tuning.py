import argparse
import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import optuna
import pandas as pd
from sklearn.metrics import average_precision_score

from analyste_scrutin.data.features import FEATURES
from analyste_scrutin.model.train import (
    CIBLE,
    DEBUT_TEST_PROPRE,
    PARAMS_XGB,
    charger,
    entrainer_xgb,
)

# Réglage sur les données d'avant le test propre uniquement : validation au 2e semestre 2025
DEBUT_VALIDATION = "2025-07-01"


def espace(trial: optuna.Trial | optuna.trial.FixedTrial, ratio: float) -> dict[str, Any]:
    poids = trial.suggest_categorical("poids_positifs", ["equilibre", "racine", "aucun"])
    return {
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
        "max_depth": trial.suggest_int("max_depth", 3, 10),
        "min_child_weight": trial.suggest_float("min_child_weight", 1, 300, log=True),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.4, 1.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 1e-2, 50, log=True),
        "reg_alpha": trial.suggest_float("reg_alpha", 1e-3, 10, log=True),
        "gamma": trial.suggest_float("gamma", 0, 5),
        "max_cat_to_onehot": trial.suggest_int("max_cat_to_onehot", 1, 16),
        "scale_pos_weight": {"equilibre": ratio, "racine": float(np.sqrt(ratio)), "aucun": 1.0}[
            poids
        ],
    }


def regler(df: pd.DataFrame, n_essais: int, device: str) -> dict[str, Any]:
    df = df[df["date_scrutin"] < pd.Timestamp(DEBUT_TEST_PROPRE)]
    train = df[df["date_scrutin"] < pd.Timestamp(DEBUT_VALIDATION)]
    valid = df[df["date_scrutin"] >= pd.Timestamp(DEBUT_VALIDATION)]
    ratio = float((1 - train[CIBLE]).sum() / train[CIBLE].sum())

    def objectif(trial: optuna.Trial) -> float:
        params = PARAMS_XGB | espace(trial, ratio)
        modele = entrainer_xgb(train, device, params)
        brut = modele.booster.predict_proba(valid[FEATURES])[:, 1]
        trial.set_user_attr("n_arbres", int(modele.booster.best_iteration + 1))
        return float(average_precision_score(valid[CIBLE], brut))

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    etude = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=0))
    etude.optimize(
        objectif,
        n_trials=n_essais,
        callbacks=[
            lambda e, t: print(
                f"essai {t.number:>3} PR-AUC {t.value:.4f} (meilleur {e.best_value:.4f})"
            )
        ],
    )
    meilleur = etude.best_trial
    params = espace(optuna.trial.FixedTrial(meilleur.params), ratio)
    n_arbres = meilleur.user_attrs["n_arbres"]
    print(f"\nMeilleur PR-AUC validation : {meilleur.value:.4f}, {n_arbres} arbres")
    return params


def main(variables: Path, sortie: Path, n_essais: int, device: str) -> None:
    params = regler(charger(variables), n_essais, device)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps(params, indent=2))
    print(json.dumps(params, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Réglage Optuna de XGBoost (avant le test propre)")
    parser.add_argument("--variables", type=Path, default=Path("data/processed/variables.parquet"))
    parser.add_argument("--sortie", type=Path, default=Path("artefacts/surprise/params.json"))
    parser.add_argument("--essais", type=int, default=40)
    parser.add_argument("--device", default=os.getenv("XGB_DEVICE", "cpu"))
    args = parser.parse_args()
    main(args.variables, args.sortie, args.essais, args.device)
