import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analyste_scrutin.app.donnees import outils, scrutins_notes

st.title("Votes inattendus")

df = scrutins_notes()
c1, c2, c3 = st.columns([1, 2, 2])
legislature = c1.selectbox("Législature", sorted(df["legislature"].unique(), reverse=True))
recherche = c2.text_input("Rechercher dans le titre", placeholder="ex. finances, retraites")
tri = c3.radio("Trier par", ["surprise totale", "date", "mises au point"], horizontal=True)

vue = df[df["legislature"] == legislature]
if recherche:
    vue = vue[vue["titre"].str.contains(recherche, case=False, na=False)]
colonne_tri = {
    "surprise totale": "surprise_totale",
    "date": "date",
    "mises au point": "mises_au_point",
}
vue = vue.sort_values(colonne_tri[tri], ascending=False).reset_index(drop=True)

st.caption(f"{len(vue)} scrutins. Cliquer une ligne pour l'examiner.")
choix = st.dataframe(
    vue[
        [
            "date",
            "titre",
            "sort",
            "dissidents",
            "dissidents_attendus",
            "surprise_max",
            "surprise_totale",
            "mises_au_point",
        ]
    ],
    hide_index=True,
    height=320,
    on_select="rerun",
    selection_mode="single-row",
    column_config={"titre": st.column_config.TextColumn(width="large")},
)
if choix.selection.rows:
    st.session_state["scrutin"] = vue.loc[choix.selection.rows[0], "scrutin_uid"]

uid = st.session_state.get("scrutin")
if not uid:
    st.stop()

o = outils()
info, surprises = o.scrutin(uid), o.surprises(uid, n=15)
st.divider()
st.subheader(info["titre"])
st.caption(f"{uid} · {info['date']} · {info['type_vote']} · demandé par {info['demandeur']}")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Sort", info["sort"])
m2.metric("Pour / contre", f"{info['pour']} / {info['contre']}")
m3.metric("Abstentions", info["abstentions"])
if "erreur" not in surprises:
    groupes = pd.DataFrame(surprises["groupes"])
    m4.metric(
        "Dissidents observés / attendus",
        f"{groupes['dissidents_observes'].sum()} / {groupes['dissidents_attendus'].sum():.1f}",
    )
    gauche, droite = st.columns([3, 2])
    with gauche:
        st.markdown("**Votes les plus surprenants** : surprise = −log p(vote observé)")
        st.dataframe(
            pd.DataFrame(surprises["votes_les_plus_surprenants"]).drop(
                columns=["depute_id", "groupe_ref"]
            ),
            hide_index=True,
            column_config={
                "p_dissidence": st.column_config.NumberColumn(format="percent"),
                "surprise": st.column_config.ProgressColumn(min_value=0, max_value=10),
            },
        )
    with droite:
        st.markdown("**Dissidents par groupe** : observés face à l'attendu du modèle")
        g = groupes[groupes["dissidents_observes"] + groupes["dissidents_attendus"] > 0.5]
        figure = go.Figure(
            [
                go.Bar(name="observés", y=g["groupe"], x=g["dissidents_observes"], orientation="h"),
                go.Bar(name="attendus", y=g["groupe"], x=g["dissidents_attendus"], orientation="h"),
            ]
        )
        figure.update_layout(barmode="group", height=360, margin={"t": 10, "b": 10})
        st.plotly_chart(figure, width="stretch")
else:
    st.info(surprises["erreur"])

st.markdown("**Position des groupes**")
st.dataframe(
    pd.DataFrame(info["positions_des_groupes"]).drop(columns="groupe_ref"), hide_index=True
)
st.page_link("pages/note.py", label="Faire analyser ce scrutin par l'agent →")
