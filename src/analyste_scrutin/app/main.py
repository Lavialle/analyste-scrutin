from pathlib import Path

import streamlit as st

PAGES = Path(__file__).parent / "pages"

st.set_page_config(page_title="Analyste de scrutin", layout="wide")
navigation = st.navigation(
    [
        st.Page(PAGES / "scrutins.py", title="Scrutins", default=True),
        st.Page(PAGES / "note.py", title="Note de l'analyste"),
        st.Page(PAGES / "performances.py", title="Performances du modèle"),
        st.Page(PAGES / "derive.py", title="Dérive"),
    ]
)
st.sidebar.caption(
    "Le modèle estime ce qui était probable avant le vote : il parle de vote attendu, "
    "pas de « vrai vote »."
)
if uid := st.session_state.get("scrutin"):
    st.sidebar.markdown(f"Scrutin sélectionné : `{uid}`")
navigation.run()
