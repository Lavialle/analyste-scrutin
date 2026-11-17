import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    precision_recall_curve,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from analyste_scrutin.data.features import CATEGORIELLES, FEATURES, NUMERIQUES

CIBLE = "dissident"
PRECISIONS = (0.2, 0.3, 0.5)
# Plis walk-forward : entraînement sur tout ce qui précède chaque début, test jusqu'au suivant
DEBUTS_PLIS = ["2025-01-01", "2025-07-01", "2026-01-01", "2026-07-01"]
DEBUT_TEST_PROPRE = "2026-01-01"
PARAMS_XGB: dict[str, Any] = {
    "n_estimators": 3000,
    "learning_rate": 0.05,
    "max_depth": 6,
    "min_child_weight": 20,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "reg_lambda": 5.0,
    "max_cat_to_onehot": 8,
    "early_stopping_rounds": 150,
}


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return np.log(p / (1 - p)).reshape(-1, 1)


@dataclass
class ModeleXGB:
    booster: xgb.XGBClassifier
    calibrateur: LogisticRegression

    def predire(self, X: pd.DataFrame) -> np.ndarray:
        brut = self.booster.predict_proba(X[FEATURES])[:, 1]
        return self.calibrateur.predict_proba(logit(brut))[:, 1]


def charger(chemin: Path) -> pd.DataFrame:
    df = pd.read_parquet(chemin)
    return df[~df["exclu"]].sort_values("date_scrutin").reset_index(drop=True)


def plis_walk_forward(
    dates: pd.Series, debuts: list[str]
) -> list[tuple[str, np.ndarray, np.ndarray]]:
    bornes = [pd.Timestamp(d) for d in debuts] + [dates.max() + pd.Timedelta(days=1)]
    return [
        (
            f"{debut:%Y-%m}",
            (dates < debut).to_numpy(),
            ((dates >= debut) & (dates < fin)).to_numpy(),
        )
        for debut, fin in zip(bornes[:-1], bornes[1:], strict=True)
    ]


def separer_validation(train: pd.DataFrame, part: float = 0.1) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Validation = la fin de la période d'entraînement, jamais un tirage aléatoire
    coupure = train["date_scrutin"].quantile(1 - part)
    return train[train["date_scrutin"] < coupure], train[train["date_scrutin"] >= coupure]


def rappel_a_precision(y: np.ndarray, p: np.ndarray, precision_min: float) -> float:
    precision, rappel, _ = precision_recall_curve(y, p)
    ok = precision >= precision_min
    return float(rappel[ok].max()) if ok.any() else 0.0


def metriques(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    m = {
        "pr_auc": float(average_precision_score(y, p)),
        "roc_auc": float(roc_auc_score(y, p)),
        "log_loss": float(log_loss(y, p)),
        "brier": float(brier_score_loss(y, p)),
        "prevalence": float(y.mean()),
    }
    m |= {f"rappel_a_p{int(pr * 100)}": rappel_a_precision(y, p, pr) for pr in PRECISIONS}
    return m


def score_b1(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    return test["taux_dissidence_depute_total"].fillna(train[CIBLE].mean()).to_numpy()


def entrainer_b2(train: pd.DataFrame) -> Pipeline:
    prep = ColumnTransformer(
        [
            (
                "num",
                make_pipeline(
                    SimpleImputer(strategy="median", add_indicator=True), StandardScaler()
                ),
                NUMERIQUES,
            ),
            ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=100), CATEGORIELLES),
        ]
    )
    X = (
        train[FEATURES]
        .astype({c: "object" for c in CATEGORIELLES})
        .fillna({c: "NA" for c in CATEGORIELLES})
    )
    modele = make_pipeline(prep, LogisticRegression(max_iter=2000, class_weight="balanced"))
    return modele.fit(X, train[CIBLE])


def predire_b2(modele: Pipeline, test: pd.DataFrame) -> np.ndarray:
    X = (
        test[FEATURES]
        .astype({c: "object" for c in CATEGORIELLES})
        .fillna({c: "NA" for c in CATEGORIELLES})
    )
    return modele.predict_proba(X)[:, 1]


def entrainer_xgb(
    train: pd.DataFrame, device: str, params: dict[str, Any] | None = None
) -> ModeleXGB:
    fit, val = separer_validation(train)
    y_fit = fit[CIBLE].to_numpy()
    reglages = {
        "scale_pos_weight": float((1 - y_fit).sum() / max(y_fit.sum(), 1)),
        "tree_method": "hist",
        "device": device,
        "enable_categorical": True,
        "eval_metric": "aucpr",
    } | (params or PARAMS_XGB)
    booster = xgb.XGBClassifier(**reglages)
    booster.fit(fit[FEATURES], y_fit, eval_set=[(val[FEATURES], val[CIBLE])], verbose=False)
    # Prédiction sur CPU : évite les copies GPU des DataFrames pandas
    booster.set_params(device="cpu")
    # scale_pos_weight décale les log-odds : Platt (a·logit + b) sur la validation le corrige,
    # reste strictement monotone (classement intact) et ne sort jamais 0 ou 1, contrairement
    # à l'isotonique dont les paliers créaient des surprises ex aequo
    brut = booster.predict_proba(val[FEATURES])[:, 1]
    calibrateur = LogisticRegression(C=1e6).fit(logit(brut), val[CIBLE])
    return ModeleXGB(booster, calibrateur)


def evaluer_split(
    train: pd.DataFrame, test: pd.DataFrame, device: str, params: dict[str, Any] | None
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "scrutin_uid": test["scrutin_uid"].to_numpy(),
            "depute_id": test["depute_id"].to_numpy(),
            "date_scrutin": test["date_scrutin"].to_numpy(),
            "y": test[CIBLE].to_numpy(),
            "B0": np.full(len(test), train[CIBLE].mean()),
            "B1": score_b1(train, test),
            "B2": predire_b2(entrainer_b2(train), test),
            "XGB": entrainer_xgb(train, device, params).predire(test),
        }
    )


def tableau(preds: pd.DataFrame) -> dict[str, dict[str, float]]:
    y = preds["y"].to_numpy()
    return {m: metriques(y, preds[m].to_numpy()) for m in ("B0", "B1", "B2", "XGB")}


def ic_bootstrap_ecart(
    preds: pd.DataFrame, a: str = "XGB", b: str = "B1", n: int = 200, graine: int = 0
) -> dict[str, float]:
    # Rééchantillonnage par scrutin entier : les votes d'un même scrutin sont corrélés
    codes, uniques = pd.factorize(preds["scrutin_uid"])
    rng = np.random.default_rng(graine)
    y, pa, pb = preds["y"].to_numpy(), preds[a].to_numpy(), preds[b].to_numpy()
    ecarts = []
    for _ in range(n):
        tirage = np.bincount(rng.integers(0, len(uniques), len(uniques)), minlength=len(uniques))
        w = tirage[codes]
        ecarts.append(
            average_precision_score(y, pa, sample_weight=w)
            - average_precision_score(y, pb, sample_weight=w)
        )
    bas, haut = np.percentile(ecarts, [2.5, 97.5])
    point = average_precision_score(y, pa) - average_precision_score(y, pb)
    return {"ecart": float(point), "ic95_bas": float(bas), "ic95_haut": float(haut)}


def sauver_modele(modele: ModeleXGB, dossier: Path) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    modele.booster.save_model(dossier / "xgb.json")
    platt = modele.calibrateur
    (dossier / "calibrateur.json").write_text(
        json.dumps({"a": float(platt.coef_[0, 0]), "b": float(platt.intercept_[0])})
    )


def main(variables: Path, sortie: Path, device: str, params_path: Path | None) -> None:
    df = charger(variables)
    params = None
    if params_path and params_path.exists():
        params = PARAMS_XGB | json.loads(params_path.read_text())
        print(f"Hyperparamètres : {params_path}")
    resultats: dict[str, Any] = {"plis": {}}

    oof = []
    for nom, m_train, m_test in plis_walk_forward(df["date_scrutin"], DEBUTS_PLIS):
        preds = evaluer_split(df[m_train], df[m_test], device, params).assign(pli=nom)
        resultats["plis"][nom] = tableau(preds)
        oof.append(preds)
        print(
            f"pli {nom} : PR-AUC "
            + "  ".join(f"{k} {v['pr_auc']:.4f}" for k, v in resultats["plis"][nom].items())
        )
    walk_forward = pd.concat(oof, ignore_index=True)
    resultats["walk_forward"] = tableau(walk_forward)

    leg16, leg17 = df[df["legislature"] == 16], df[df["legislature"] == 17]
    regime = evaluer_split(leg16, leg17, device, params).assign(pli="16->17")
    resultats["16_vers_17"] = tableau(regime)

    wf = resultats["walk_forward"]
    # Optuna ne voit que les données d'avant 2026 : les plis 2026 sont le test propre
    propre = walk_forward[walk_forward["date_scrutin"] >= pd.Timestamp(DEBUT_TEST_PROPRE)]
    resultats["test_propre"] = tableau(propre)
    ic = ic_bootstrap_ecart(propre)
    resultats["barriere_1"] = {"passe": ic["ic95_bas"] > 0, "periode": f">= {DEBUT_TEST_PROPRE}"}
    resultats["barriere_1"] |= ic

    sortie.mkdir(parents=True, exist_ok=True)
    pd.concat([walk_forward, regime], ignore_index=True).to_parquet(
        sortie / "predictions_test.parquet", index=False
    )
    sauver_modele(entrainer_xgb(df, device, params), sortie / "modele")
    (sortie / "metriques.json").write_text(json.dumps(resultats, indent=2, ensure_ascii=False))

    print("\n" + pd.DataFrame(wf).T.round(4).to_string())
    print("\n16 -> 17 :\n" + pd.DataFrame(resultats["16_vers_17"]).T.round(4).to_string())
    print("\nTest propre :\n" + pd.DataFrame(resultats["test_propre"]).T.round(4).to_string())
    b = resultats["barriere_1"]
    print(
        f"\nBarrière 1, écart PR-AUC XGB - B1 = {b['ecart']:.4f} "
        f"[IC95 {b['ic95_bas']:.4f} ; {b['ic95_haut']:.4f}] : {'PASSE' if b['passe'] else 'ÉCHOUE'}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Baselines B0/B1/B2, XGBoost walk-forward, barrière 1"
    )
    parser.add_argument("--variables", type=Path, default=Path("data/processed/variables.parquet"))
    parser.add_argument("--sortie", type=Path, default=Path("artefacts/surprise"))
    parser.add_argument("--device", default=os.getenv("XGB_DEVICE", "cpu"))
    parser.add_argument("--params", type=Path, default=Path("artefacts/surprise/params.json"))
    args = parser.parse_args()
    main(args.variables, args.sortie, args.device, args.params)
