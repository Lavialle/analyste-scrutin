import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import streamlit as st

from analyste_scrutin.agent.outils import Outils

DONNEES = Path("data")
ARTEFACTS = Path("artefacts")
NOTES = DONNEES / "notes"
LIBELLES_CAS = {
    "dissidence": "dissidence inattendue",
    "alignement": "alignement inattendu",
}


@st.cache_resource
def outils() -> Outils:
    return Outils(DONNEES)


@st.cache_data
def scrutins_notes() -> pd.DataFrame:
    return (
        duckdb.connect()
        .execute(
            f"""
            SELECT s.scrutin_uid, any_value(s.legislature) AS legislature,
                   any_value(s.date_scrutin)::DATE AS date, any_value(t.titre) AS titre,
                   any_value(t.sort_code) AS sort, sum(s.dissident)::INT AS dissidents,
                   round(sum(s.p_dissidence), 1) AS dissidents_attendus,
                   round(max(s.surprise), 2) AS surprise_max,
                   round(sum(s.surprise), 1) AS surprise_totale,
                   count(s.mise_au_point)::INT AS mises_au_point
            FROM read_parquet('{DONNEES / "processed/surprises.parquet"}') s
            JOIN read_parquet('{DONNEES / "an/scrutins.parquet"}') t USING (scrutin_uid)
            GROUP BY s.scrutin_uid
            """
        )
        .df()
    )


@st.cache_data
def lire_json(chemin: Path) -> dict[str, Any]:
    resultat: dict[str, Any] = json.loads(chemin.read_text())
    return resultat


@st.cache_data
def predictions_test() -> pd.DataFrame:
    return pd.read_parquet(ARTEFACTS / "surprise/predictions_test.parquet")


def note_en_cache(uid: str) -> dict[str, Any] | None:
    chemin = NOTES / f"{uid}.json"
    return json.loads(chemin.read_text()) if chemin.exists() else None


def sauver_note(uid: str, analyse: dict[str, Any]) -> None:
    NOTES.mkdir(parents=True, exist_ok=True)
    (NOTES / f"{uid}.json").write_text(json.dumps(analyse, ensure_ascii=False, indent=1))
