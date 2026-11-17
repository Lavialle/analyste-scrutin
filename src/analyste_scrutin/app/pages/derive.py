import pandas as pd
import streamlit as st

from analyste_scrutin.app.donnees import ARTEFACTS, lire_json

st.title("Dérive des variables et des scores")

synthese = lire_json(ARTEFACTS / "monitoring/derive.json")
c1, c2, c3 = st.columns(3)
c1.metric("Colonnes en dérive", f"{synthese['part_colonnes_en_derive']:.0%}")
c2.metric("Référence", " → ".join(synthese["reference"]))
c3.metric("Période courante", " → ".join(synthese["courant"]))
st.caption(
    "Les compteurs cumulés (n_votes_*) dérivent mécaniquement au fil de la législature. "
    "La dérive des scores (p_dissidence, surprise) est celle qui menace la notation."
)

colonnes = pd.DataFrame(synthese["colonnes"]).T.sort_values("valeur", ascending=False)
st.dataframe(colonnes, column_config={"valeur": st.column_config.NumberColumn(format="%.3f")})

with st.expander("Rapport Evidently complet", expanded=False):
    # Rapport produit par notre pipeline (contenu de confiance), servi tel quel dans l'iframe
    st.iframe(ARTEFACTS / "monitoring/derive.html", height=900)
