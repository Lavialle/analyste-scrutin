import numpy as np
import pandas as pd
import pytest

from analyste_scrutin.data.features import CATEGORIELLES, FEATURES, NUMERIQUES
from analyste_scrutin.model.train import (
    entrainer_xgb,
    ic_bootstrap_ecart,
    metriques,
    plis_walk_forward,
    rappel_a_precision,
    separer_validation,
)


def donnees(n: int = 4000, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({c: rng.random(n) for c in NUMERIQUES})
    for c in CATEGORIELLES:
        df[c] = pd.Categorical(rng.choice(["a", "b", "c"], n))
    logit = -3.5 + 4 * df["taux_dissidence_depute_total"] + (df["relation_initiateur"] == "a") * 1.0
    df["dissident"] = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    df["date_scrutin"] = pd.Timestamp("2025-01-01") + pd.to_timedelta(
        rng.integers(0, 365, n), unit="D"
    )
    return df.sort_values("date_scrutin").reset_index(drop=True)


def test_plis_strictement_temporels() -> None:
    dates = pd.Series(pd.date_range("2024-10-01", "2026-03-01", freq="D"))
    plis = plis_walk_forward(dates, ["2025-01-01", "2025-07-01"])
    assert [p[0] for p in plis] == ["2025-01", "2025-07"]
    for _, train, test in plis:
        assert dates[train].max() < dates[test].min()
        assert not (train & test).any()
    assert dates[plis[-1][2]].max() == dates.max()


def test_validation_apres_entrainement() -> None:
    fit, val = separer_validation(donnees())
    assert fit["date_scrutin"].max() < val["date_scrutin"].min()


def test_rappel_a_precision() -> None:
    y = np.array([1, 1, 0, 0, 1, 0])
    p = np.array([0.9, 0.8, 0.7, 0.3, 0.2, 0.1])
    assert rappel_a_precision(y, p, 1.0) == pytest.approx(2 / 3)
    assert rappel_a_precision(y, p, 0.5) == pytest.approx(1.0)


def test_b0_pr_auc_egale_prevalence() -> None:
    y = np.array([0] * 97 + [1] * 3)
    m = metriques(y, np.full(100, 0.03))
    assert m["pr_auc"] == pytest.approx(m["prevalence"])


def test_xgb_apprend_et_calibre() -> None:
    df = donnees()
    train, test = df.iloc[:3000], df.iloc[3000:]
    params = {
        "n_estimators": 200,
        "learning_rate": 0.1,
        "max_depth": 3,
        "early_stopping_rounds": 20,
    }
    modele = entrainer_xgb(train, "cpu", params)
    p = modele.predire(test[FEATURES])
    assert ((p > 0) & (p < 1)).all()
    # Calibration strictement monotone : le classement du booster est conservé, sans ex aequo créé
    brut = modele.booster.predict_proba(test[FEATURES])[:, 1]
    assert (pd.Series(p).rank().to_numpy() == pd.Series(brut).rank().to_numpy()).all()
    assert metriques(test["dissident"].to_numpy(), p)["pr_auc"] > test["dissident"].mean()
    # Calibré : la moyenne prédite reste proche de la prévalence malgré scale_pos_weight
    assert abs(p.mean() - test["dissident"].mean()) < 0.05


def test_ic_bootstrap_detecte_un_vrai_ecart_et_pas_un_faux() -> None:
    rng = np.random.default_rng(1)
    n = 6000
    y = (rng.random(n) < 0.05).astype(int)
    preds = pd.DataFrame(
        {
            "scrutin_uid": rng.integers(0, 300, n).astype(str),
            "y": y,
            "B1": rng.random(n),
            "XGB": y * 0.5 + rng.random(n),
            "BRUIT": rng.random(n),
        }
    )
    assert ic_bootstrap_ecart(preds, n=50)["ic95_bas"] > 0
    assert ic_bootstrap_ecart(preds, a="BRUIT", n=50)["ic95_bas"] < 0
