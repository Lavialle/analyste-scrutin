import pandas as pd
import pytest

from analyste_scrutin.data.labels import (
    construire_labels,
    corriger_groupe_inconnu,
    positions_groupe,
    taux_loyaute,
)

D = pd.Timestamp("2025-01-15")


def votes(lignes: list[tuple]) -> pd.DataFrame:
    df = pd.DataFrame(
        lignes, columns=["scrutin_uid", "groupe_ref", "depute_id", "vote", "par_delegation"]
    )
    return df.assign(date_scrutin=D)


def contexte(**surcharges: pd.DataFrame) -> dict[str, pd.DataFrame]:
    base = {
        "scrutins": pd.DataFrame({"scrutin_uid": ["S1", "S2"], "lieu_vote": [None, None]}),
        "groupes": pd.DataFrame(
            {"id": ["G1", "G2", "NI"], "libelleAbrev": ["A", "B", "NI"], "libelleAbrege": None}
        ),
        "mandats": pd.DataFrame(
            columns=["depute_id", "groupe_ref", "date_debut", "date_fin"]
        ).astype({"date_debut": "datetime64[ns]", "date_fin": "datetime64[ns]"}),
        "groupes_scrutin": pd.DataFrame(
            columns=["scrutin_uid", "groupe_ref", "position_majoritaire"]
        ),
        "mises_au_point": pd.DataFrame(columns=["scrutin_uid", "acteur_ref", "position"]),
    }
    return base | surcharges


def test_position_groupe_et_egalite() -> None:
    v = votes(
        [
            ("S1", "G1", "A", "pour", False),
            ("S1", "G1", "B", "pour", False),
            ("S1", "G1", "C", "contre", False),
            ("S1", "G2", "D", "pour", False),
            ("S1", "G2", "E", "contre", False),
            ("S1", "G2", "F", "non_votant", False),
        ]
    )
    p = positions_groupe(v).set_index("groupe_ref")
    assert p.loc["G1", "position_groupe"] == "pour" and not p.loc["G1", "egalite"]
    assert p.loc["G1", "part_majoritaire"] == pytest.approx(2 / 3)
    assert p.loc["G2", "egalite"] and p.loc["G2", "n_votants_groupe"] == 2


def test_labels_dissidence_et_exclusions() -> None:
    v = votes(
        [
            ("S1", "G1", "A", "pour", False),
            ("S1", "G1", "B", "pour", False),
            ("S1", "G1", "C", "abstention", False),  # abstention face à "pour" = dissidence
            ("S1", "G1", "D", "contre", True),  # délégation : signalée, pas supprimée
            ("S1", "G1", "E", "non_votant", False),  # non-votant : pas de label
            ("S1", "G2", "F", "pour", False),
            ("S1", "G2", "G", "contre", False),  # égalité dans G2
            ("S1", "NI", "H", "pour", False),
            ("S1", "NI", "I", "pour", False),
        ]
    )
    c = contexte()
    lab = construire_labels(
        v, c["scrutins"], c["groupes"], c["mandats"], c["groupes_scrutin"], c["mises_au_point"]
    ).set_index("depute_id")

    assert "E" not in lab.index
    assert lab.loc[["A", "B", "C", "D"], "dissident"].tolist() == [0, 0, 1, 1]
    assert lab.loc["D", "motif_exclusion"] == "delegation"
    assert lab.loc["F", "motif_exclusion"] == "egalite_groupe"
    assert lab.loc["H", "motif_exclusion"] == "non_inscrit"
    assert not lab.loc[["A", "B", "C"], "exclu"].any()


def test_congres_exclu() -> None:
    v = votes([("S1", "G1", "A", "pour", False), ("S2", "G1", "A", "pour", False)])
    c = contexte(
        scrutins=pd.DataFrame({"scrutin_uid": ["S1", "S2"], "lieu_vote": [None, "Congrès"]})
    )
    lab = construire_labels(
        v, c["scrutins"], c["groupes"], c["mandats"], c["groupes_scrutin"], c["mises_au_point"]
    )
    assert lab["scrutin_uid"].tolist() == ["S1"]


def test_corriger_groupe_inconnu_par_mandat_en_cours() -> None:
    v = votes([("S1", "PO0", "A", "pour", False), ("S1", "G1", "B", "pour", False)])
    mandats = pd.DataFrame(
        {
            "depute_id": ["A", "A"],
            "groupe_ref": ["G_ANCIEN", "G2"],
            "date_debut": pd.to_datetime(["2024-07-18", "2024-12-01"]),
            "date_fin": pd.to_datetime(["2024-11-30", None]),
        }
    )
    assert corriger_groupe_inconnu(v, mandats)["groupe_ref"].tolist() == ["G2", "G1"]


def test_taux_loyaute() -> None:
    lab = pd.DataFrame(
        {
            "dissident": [0, 0, 1, 1],
            "exclu": [False, False, False, True],
            "motif_exclusion": [None, None, None, "delegation"],
        }
    )
    assert taux_loyaute(lab) == pytest.approx(0.5)
    assert taux_loyaute(lab, avec_delegations=False) == pytest.approx(2 / 3)
