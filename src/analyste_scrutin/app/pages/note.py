from dataclasses import asdict

import streamlit as st

from analyste_scrutin.agent.agent import mode_redaction
from analyste_scrutin.app.donnees import note_en_cache, outils, sauver_note

st.title("Note de l'analyste")

mode = mode_redaction()
if mode == "off":
    st.info("Panneau désactivé par le chef d'édition : la section des votes s'écrit à la main.")
    st.stop()
brouillon = mode == "brouillons"
if not brouillon:
    st.warning("Brouillons suspendus : faits seulement, la section des votes s'écrit à la main.")

uid = st.text_input("Scrutin", value=st.session_state.get("scrutin", ""))
if not uid:
    st.info("Choisir un scrutin dans la page Scrutins, ou saisir son identifiant.")
    st.stop()
st.session_state["scrutin"] = uid

analyse = note_en_cache(uid)
if analyse is None:
    st.warning("Pas encore de note pour ce scrutin. L'analyse appelle Gemini (payant).")
    if st.button("Lancer l'analyse", type="primary"):
        from analyste_scrutin.agent.agent import Agent

        with st.spinner("L'agent consulte les outils puis transmet les faits au rédacteur…"):
            analyse = asdict(Agent(outils(), brouillon=brouillon).analyser(uid))
        # Une analyse sans brouillon n'est pas mise en cache : elle masquerait la note ensuite
        if brouillon:
            sauver_note(uid, analyse)
    else:
        st.stop()
else:
    st.caption("Note en cache : aucun appel à Gemini.")

trace = analyse.get("trace_id")
if brouillon:
    st.markdown(analyse["note"])
    deja_notes = st.session_state.setdefault("pouces_envoyes", set())
    pouce = st.feedback("thumbs", key=f"pouce_{uid}")
    if pouce is not None and trace and trace not in deja_notes:
        from analyste_scrutin.agent.agent import envoyer_pouce

        envoyer_pouce(trace, pouce_leve=pouce == 1)
        deja_notes.add(trace)
        st.toast("Avis envoyé à Langfuse")

with st.expander("Faits transmis au rédacteur", expanded=not brouillon):
    st.json(analyse["faits"] or {})
with st.expander(f"Appels d'outils ({len(analyse['appels'])})"):
    for nom, args in analyse["appels"]:
        if nom != "rediger":
            st.code(f"{nom}({', '.join(f'{k}={v!r}' for k, v in args.items())})", language="python")
if trace:
    st.caption(f"Trace Langfuse : `{trace}`")
