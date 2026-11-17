import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sklearn.metrics import precision_recall_curve

from analyste_scrutin.app.donnees import ARTEFACTS, lire_json, predictions_test

COLONNES = ["pr_auc", "roc_auc", "log_loss", "rappel_a_p30", "rappel_a_p50"]

st.title("Performances du modèle de surprise")
st.caption(
    "B0 : prévalence · B1 : taux de dissidence passé du député · B2 : régression logistique · "
    "XGB : XGBoost calibré. La classe est rare (≈ 3 %) : la PR-AUC compte, pas l'exactitude."
)

m = lire_json(ARTEFACTS / "surprise/metriques.json")
b = m["barriere_1"]
c1, c2, c3 = st.columns(3)
c1.metric("Barrière 1 (PR-AUC XGB > B1)", "passée" if b["passe"] else "échouée")
c2.metric("Écart de PR-AUC XGB − B1", f"{b['ecart']:.3f}")
c3.metric("IC 95 % (bootstrap par scrutin)", f"[{b['ic95_bas']:.3f} ; {b['ic95_haut']:.3f}]")

onglets = st.tabs(["Test 2026", "Walk-forward", "16e → 17e législature"])
for onglet, cle in zip(onglets, ["test_propre", "walk_forward", "16_vers_17"], strict=True):
    onglet.dataframe(pd.DataFrame(m[cle]).T[COLONNES].round(3))

gauche, droite = st.columns(2)
with gauche:
    st.markdown("**Courbes précision-rappel, test 2026**")
    p = predictions_test()
    p = p[p["pli"].isin(["2026-01", "2026-07"])]
    figure = go.Figure()
    for modele in ["B1", "B2", "XGB"]:
        precision, rappel, _ = precision_recall_curve(p["y"], p[modele])
        pas = max(len(rappel) // 400, 1)
        figure.add_scatter(x=rappel[::pas], y=precision[::pas], name=modele, mode="lines")
    figure.add_hline(y=p["y"].mean(), line_dash="dot", annotation_text="prévalence")
    figure.update_layout(xaxis_title="rappel", yaxis_title="précision", height=380)
    st.plotly_chart(figure, width="stretch")
with droite:
    st.markdown("**Notation semestre par semestre** (modèle entraîné sur le passé seul)")
    n = pd.DataFrame(lire_json(ARTEFACTS / "surprise/notation.json")["semestres"]).T
    figure = go.Figure()
    figure.add_scatter(x=n.index, y=n["pr_auc"], name="PR-AUC", mode="lines+markers")
    figure.add_scatter(x=n.index, y=n["prevalence"], name="prévalence", mode="lines")
    figure.update_layout(height=380, yaxis_title="PR-AUC")
    st.plotly_chart(figure, width="stretch")
