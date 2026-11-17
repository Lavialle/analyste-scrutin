from typing import Any

from analyste_scrutin.agent.outils import Outils

SURPRISE_FORTE = 3.0  # p(vote observé) < 5 %
P_ALIGNEMENT = 0.5
MAX_CAS = 3
MAX_NOMS = 8
# Ordre de priorité quand un scrutin offre plus de MAX_CAS cas
PRIORITE = [
    "erreur_de_vote",
    "fronde_collective",
    "alliance_inhabituelle",
    "dissidence_isolee",
    "alignement_inattendu",
]


def fr(x: float | None) -> str:
    return "inconnu" if x is None else f"{x}".replace(".", ",")


def pct(p: float) -> str:
    return f"{p:.0%}" if p >= 0.01 else "moins de 1 %"


def noms(liste: list[str]) -> list[str]:
    if len(liste) <= MAX_NOMS:
        return liste
    return [*liste[:MAX_NOMS], f"et {len(liste) - MAX_NOMS} autres"]


def est_fronde(groupe: dict[str, Any]) -> bool:
    obs, att = groupe["dissidents_observes"], groupe["dissidents_attendus"]
    return bool(obs >= 3 and obs >= 5 * max(att, 0.2))


def cas_frondes(o: Outils, uid: str, groupes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cas = []
    for g in filter(est_fronde, groupes):
        c = o.cohesion_groupe(g["groupe_ref"], uid)
        dissidents = c["liste_des_dissidents"]
        votes = {d["vote"] for d in dissidents}
        cas.append(
            {
                "type": "fronde_collective",
                "groupe": g["groupe"],
                "deputes": noms([d["depute"] for d in dissidents]),
                "vote": votes.pop() if len(votes) == 1 else "partagé",
                "elements": [
                    f"{g['dissidents_observes']} dissidents sur {g['votants']} votants du groupe, "
                    f"pour {fr(g['dissidents_attendus'])} attendus par le modèle",
                    f"indice d'accord du groupe : {fr(c['indice_accord'])} sur ce scrutin, contre "
                    f"{fr(c['indice_accord_moyen_90j'])} en moyenne sur 90 jours "
                    f"({c['scrutins_90j']} scrutins)",
                ],
            }
        )
    return cas


def cas_mises_au_point(
    o: Outils, uid: str, votes: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    cas = []
    for m in o.mises_au_point(uid)["mises_au_point"]:
        if m["vote_enregistre"] is None or m["vote_enregistre"] == m["position_voulue"]:
            continue
        elements = [
            f"vote enregistré : {m['vote_enregistre']} ; position déclarée ensuite "
            f"(mise au point) : {m['position_voulue']}"
        ]
        if v := votes.get(m["depute_id"]):
            elements.append(
                f"probabilité de dissidence estimée avant le vote : {pct(v['p_dissidence'])}"
            )
        cas.append(
            {
                "type": "erreur_de_vote",
                "groupe": m["groupe"] or "non-inscrit",
                "deputes": [m["depute"]],
                "vote": m["vote_enregistre"],
                "position_groupe": m["position_groupe"],
                "elements": elements,
            }
        )
    return cas


def cas_isoles(
    o: Outils, uid: str, date: str, votes: list[dict[str, Any]], exclus: set[str]
) -> list[dict[str, Any]]:
    cas = []
    similaires = o.votes_similaires(uid)
    recidive = {
        r["depute_id"]: r for r in similaires.get("dissidents_surprenants_sur_le_texte", [])
    }
    for v in votes:
        if v["sens"] != "dissidence" or v["surprise"] < SURPRISE_FORTE:
            continue
        if v["depute_id"] in exclus or v["groupe_ref"] in exclus:
            continue
        h = o.historique_depute(v["depute_id"], jusqu_au=date)
        elements = [
            f"probabilité de dissidence estimée avant le vote : {pct(v['p_dissidence'])}",
            f"taux de dissidence passé : {pct(h['taux_dissidence'] or 0)} sur "
            f"{h['votes_etiquetes']} votes",
        ]
        if r := recidive.get(v["depute_id"]):
            elements.append(
                f"ce député compte {r['dissidences_sur_le_texte']} autre(s) dissidence(s) "
                f"sur ses {r['votes_sur_le_texte']} autres votes du même texte"
            )
        cas.append(
            {
                "type": "dissidence_isolee",
                "groupe": v["groupe"],
                "deputes": [v["depute"]],
                "vote": v["vote"],
                "position_groupe": v["position_groupe"],
                "elements": elements,
            }
        )
    return cas


def cas_alignements(votes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "type": "alignement_inattendu",
            "groupe": v["groupe"],
            "deputes": [v["depute"]],
            "vote": v["vote"],
            "position_groupe": v["position_groupe"],
            "elements": [
                "le modèle attendait une dissidence avec une probabilité de "
                f"{pct(v['p_dissidence'])}"
            ],
        }
        for v in votes
        if v["sens"] == "alignement" and v["p_dissidence"] >= P_ALIGNEMENT
    ]


def cas_alliance(positions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    par_bloc: dict[str, set[str]] = {}
    for p in positions:
        if p["bloc"] in {"gauche", "centre", "extreme_droite"} and p["position"]:
            par_bloc.setdefault(p["bloc"], set()).add(p["position"])
    gauche, centre, ed = (par_bloc.get(b, set()) for b in ("gauche", "centre", "extreme_droite"))
    # Gauche et extrême droite unanimes ensemble, face à un bloc central unanime en sens inverse
    if not (len(gauche) == len(ed) == len(centre) == 1 and gauche == ed and gauche != centre):
        return []
    commune, inverse = next(iter(gauche)), next(iter(centre))
    groupes = sorted(p["groupe"] for p in positions if p["bloc"] in {"gauche", "extreme_droite"})
    return [
        {
            "type": "alliance_inhabituelle",
            "groupe": ", ".join(groupes),
            "vote": commune,
            "elements": [
                f"les groupes de gauche et d'extrême droite ({', '.join(groupes)}) ont tous "
                f"voté {commune}, le bloc central {inverse}"
            ],
        }
    ]


def construire_faits(o: Outils, uid: str) -> dict[str, Any] | None:
    s = o.surprises(uid, n=10)
    if "erreur" in s:
        return None
    info = o.scrutin(uid)
    votes = s["votes_les_plus_surprenants"]
    frondes = cas_frondes(o, uid, s["groupes"])
    erreurs = cas_mises_au_point(o, uid, {v["depute_id"]: v for v in votes})
    # Un député déjà couvert par une fronde ou une mise au point n'est pas repris en isolé
    deja = {g["groupe_ref"] for g in s["groupes"] if est_fronde(g)}
    deja |= {v["depute_id"] for v in votes if v["mise_au_point"]}
    cas = (
        erreurs
        + frondes
        + cas_alliance(info["positions_des_groupes"])
        + cas_isoles(o, uid, info["date"], votes, deja)
        + cas_alignements(votes)
    )
    if not cas:
        return None
    cas = sorted(cas, key=lambda c: PRIORITE.index(c["type"]))[:MAX_CAS]
    contexte = [
        f"résultat : {info['pour']} pour, {info['contre']} contre, "
        f"{info['abstentions']} abstentions"
    ]
    if info["demandeur"]:
        demandeurs = "; ".join(info["demandeur"].replace("\r", "\n").split("\n"))
        contexte.append(f"scrutin public demandé par : {demandeurs}")
    return {
        "scrutin": {
            "uid": uid,
            "date": info["date"],
            "titre": info["titre"],
            "sort": info["sort"],
        },
        "cas": cas,
        "contexte": contexte,
    }
