import numpy as np
import pandas as pd
import pytest

from analyste_scrutin.model.surprise import assembler, semestres, surprise
from analyste_scrutin.monitoring.derive import fenetres


def test_surprise_est_moins_log_p_du_vote_observe() -> None:
    s = surprise(np.array([1, 0, 1, 0]), np.array([0.1, 0.1, 0.9, 0.9]))
    assert s == pytest.approx(-np.log([0.1, 0.9, 0.9, 0.1]))
    # Dissidence improbable et alignement improbable sont aussi surprenants l'un que l'autre
    assert s[0] == pytest.approx(s[3])


def test_surprise_finie_aux_bornes() -> None:
    assert np.isfinite(surprise(np.array([1, 0]), np.array([0.0, 1.0]))).all()


def test_semestres_couvrent_tout_sans_chevauchement() -> None:
    dates = pd.Series(pd.date_range("2022-07-01", "2024-03-15", freq="D"))
    bornes = semestres(dates, "2023-01-01")
    assert [d.strftime("%Y-%m") for d, _ in bornes] == ["2023-01", "2023-07", "2024-01"]
    assert all(f == d for (_, f), (d, _) in zip(bornes[:-1], bornes[1:], strict=False))
    assert bornes[-1][1] > dates.max()


def test_assembler_classe_par_surprise_dans_chaque_scrutin() -> None:
    notes = pd.DataFrame(
        {
            "scrutin_uid": ["S1", "S1", "S1", "S2"],
            "depute_id": ["A", "B", "C", "A"],
            "dissident": [0, 1, 0, 1],
            "p_dissidence": [0.01, 0.05, 0.6, 0.5],
            "date_scrutin": pd.Timestamp("2025-01-01"),
        }
    )
    labels = notes[["scrutin_uid", "depute_id"]].assign(
        numero_scrutin=1,
        vote="pour",
        position_groupe="pour",
        part_majoritaire=1.0,
        n_votants_groupe=3,
        position_officielle="pour",
        mise_au_point=None,
    )
    df = assembler(notes, labels)
    s1 = df[df["scrutin_uid"] == "S1"].set_index("depute_id")
    assert s1.loc["B", "rang_scrutin"] == 1 and s1.loc["B", "sens"] == "dissidence"
    assert s1.loc["C", "rang_scrutin"] == 2 and s1.loc["C", "sens"] == "alignement"
    assert len(df) == len(notes)


def test_fenetres_derive_disjointes() -> None:
    df = pd.DataFrame({"date_scrutin": pd.date_range("2024-01-01", "2025-12-31", freq="D")})
    reference, courant = fenetres(df, 90, 365)
    assert reference["date_scrutin"].max() < courant["date_scrutin"].min()
    assert len(courant) == 90 and len(reference) == 365
