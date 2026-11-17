import numpy as np
import pandas as pd
import pytest

from analyste_scrutin.data.features import (
    FEATURES,
    INTERDITES,
    historiques,
    texte_cle,
    type_vote,
)


def labels(lignes: list[tuple]) -> pd.DataFrame:
    df = pd.DataFrame(
        lignes,
        columns=["scrutin_uid", "depute_id", "groupe_ref", "date_scrutin", "vote", "dissident"],
    )
    pos = df.groupby("scrutin_uid")["vote"].agg(lambda v: v.mode().iloc[0])
    return df.assign(
        date_scrutin=pd.to_datetime(df["date_scrutin"]),
        position_groupe=df["scrutin_uid"].map(pos),
        part_majoritaire=0.8,
        egalite=False,
        motif_exclusion=None,
        initiateur_groupe="G1",
        texte_cle="projet de loi x",
        theme="economie",
    )


CLES_HIST = ("depute_id", "groupe_ref", "autre", "texte_cle", "initiateur_groupe", "theme", "jour")


def ligne(h: pd.DataFrame, **cles: str) -> pd.Series:
    masque = np.logical_and.reduce([h[k] == v for k, v in cles.items()])
    return h[masque].iloc[0]


def test_aucune_variable_interdite() -> None:
    assert not set(FEATURES) & INTERDITES


def test_strictement_avant_meme_jour_exclu() -> None:
    lab = labels(
        [
            ("S1", "A", "G1", "2025-01-01", "pour", 1),
            ("S2", "A", "G1", "2025-01-02", "pour", 1),
            ("S3", "A", "G1", "2025-01-02", "contre", 0),
        ]
    )
    dep = historiques(lab)["depute"]
    dep["jour"] = pd.to_datetime(dep["jour"])
    j1 = ligne(dep, depute_id="A", jour=pd.Timestamp("2025-01-01"))
    j2 = ligne(dep, depute_id="A", jour=pd.Timestamp("2025-01-02"))
    assert (j1["n_total"], j1["k_total"]) == (0, 0)
    assert (j2["n_total"], j2["k_total"]) == (1, 1)


def test_bornes_de_fenetre_90j() -> None:
    lab = labels(
        [
            ("S1", "A", "G1", "2025-01-01", "pour", 1),  # J-91 : hors fenêtre
            ("S2", "A", "G1", "2025-01-02", "pour", 1),  # J-90 : dans la fenêtre
            ("S3", "A", "G1", "2025-04-02", "pour", 0),
        ]
    )
    dep = historiques(lab)["depute"]
    dep["jour"] = pd.to_datetime(dep["jour"])
    cible = ligne(dep, depute_id="A", jour=pd.Timestamp("2025-04-02"))
    assert cible["n_90j"] == 1 and cible["n_total"] == 2


def test_perturber_le_jour_cible_ne_change_aucune_variable() -> None:
    rng = np.random.default_rng(0)
    jours = pd.date_range("2025-01-01", periods=40)
    lignes = [
        (
            f"S{j}_{s}",
            f"D{d}",
            f"G{d % 3}",
            jour,
            rng.choice(["pour", "contre"]),
            int(rng.random() < 0.1),
        )
        for j, jour in enumerate(jours)
        for s in range(2)
        for d in range(9)
    ]
    lab = labels(lignes)
    dernier = lab["date_scrutin"] == jours[-1]
    perturbe = lab.copy()
    perturbe.loc[dernier, "dissident"] = 1 - perturbe.loc[dernier, "dissident"]
    perturbe.loc[dernier, "vote"] = "abstention"
    perturbe.loc[dernier, "part_majoritaire"] = 0.34

    avant, apres = historiques(lab), historiques(perturbe)
    for nom in avant:
        a = avant[nom].assign(jour=pd.to_datetime(avant[nom]["jour"]))
        b = apres[nom].assign(jour=pd.to_datetime(apres[nom]["jour"]))
        cles = [c for c in a.columns if c in CLES_HIST]
        a = a[a["jour"] == jours[-1]].sort_values(cles).reset_index(drop=True)
        b = b[b["jour"] == jours[-1]].sort_values(cles).reset_index(drop=True)
        assert len(a) > 0
        pd.testing.assert_frame_equal(a, b, check_dtype=False)


def test_texte_cle() -> None:
    titres = pd.Series(
        [
            "l'amendement n° 12 de M. X à l'article 2 du projet de loi de finances pour 2025 "
            "(première lecture).",
            "la motion de censure",
        ]
    )
    assert texte_cle(titres).tolist()[0] == "projet de loi de finances pour 2025"
    assert pd.isna(texte_cle(titres).iloc[1])


@pytest.mark.parametrize(
    ("titre", "attendu"),
    [
        ("l'amendement n° 12 de M. X", "amendement"),
        ("le sous-amendement n° 100 de M. Y", "sous_amendement"),
        ("l’article 3 du projet de loi", "article"),
        ("l'ensemble du projet de loi", "ensemble"),
        ("la motion de rejet préalable", "motion"),
        ("la déclaration du Gouvernement", "autre"),
    ],
)
def test_type_vote(titre: str, attendu: str) -> None:
    assert type_vote(pd.Series([titre])).iloc[0] == attendu
