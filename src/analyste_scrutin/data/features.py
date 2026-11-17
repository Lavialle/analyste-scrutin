import argparse
import re
from collections import defaultdict
from importlib.resources import files
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd

FENETRES_JOURS = {"30j": 30, "90j": 90, "180j": 180, "total": None}

CATEGORIELLES = [
    "bloc_depute",
    "type_vote",
    "code_type_vote",
    "initiateur_type",
    "relation_initiateur",
    "theme",
]
NUMERIQUES = [
    "soutien_gouv_depute",
    "est_auteur",
    "taux_dissidence_depute_30j",
    "taux_dissidence_depute_90j",
    "taux_dissidence_depute_180j",
    "taux_dissidence_depute_total",
    "n_votes_depute_90j",
    "n_votes_depute_total",
    "tendance_dissidence",
    "cohesion_groupe_90j",
    "proximite_initiateur_90j",
    "n_proximite_initiateur_90j",
    "taux_dissidence_groupe_90j",
    "taux_dissidence_depute_texte",
    "n_votes_depute_texte",
    "taux_dissidence_groupe_texte",
    "taux_dissidence_depute_initiateur",
    "n_votes_depute_initiateur",
    "taux_dissidence_depute_theme",
    "amendements_identiques",
    "amendement_suppression",
]
FEATURES = CATEGORIELLES + NUMERIQUES
# Calculées à partir du vote lui-même : définissent le label, jamais des variables
INTERDITES = {
    "vote",
    "position_groupe",
    "part_majoritaire",
    "n_votants_groupe",
    "egalite",
    "position_officielle",
    "mise_au_point",
    "par_delegation",
}

RE_AUTEUR = re.compile(
    r"amendement(?: de suppression)? n°\s?\S+(?: rectifié)? "
    r"(?:de (?P<civ>M\.|Mme) (?P<nom>.+)|(?P<gouv>du Gouvernement)|(?P<com>de la commission))",
    flags=re.IGNORECASE,
)


def normaliser(s: pd.Series) -> pd.Series:
    return (
        s.fillna("")
        .str.replace("’", "'")
        .str.normalize("NFKD")
        .str.encode("ascii", "ignore")
        .str.decode("ascii")
        .str.lower()
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )


def referentiel(nom: str) -> pd.DataFrame:
    with (files("analyste_scrutin.data.referentiel") / nom).open(encoding="utf-8") as f:
        return pd.read_csv(f)


def type_vote(titres: pd.Series) -> pd.Series:
    t = normaliser(titres).str.replace(r"^(l'|le |la |les )", "", regex=True)
    return pd.Series(
        np.select(
            [
                t.str.startswith("sous-amend"),
                t.str.startswith("amendement"),
                t.str.startswith("article"),
                t.str.startswith("ensemble"),
                t.str.startswith("motion"),
            ],
            ["sous_amendement", "amendement", "article", "ensemble", "motion"],
            default="autre",
        ),
        index=titres.index,
    )


def texte_cle(titres: pd.Series) -> pd.Series:
    t = normaliser(titres).str.extract(r"((?:projet|proposition) de loi.*?)(?: \(|$)")[0]
    return t.where(t.str.len() > 0)


def groupes_a_date(mandats: pd.DataFrame) -> dict[Any, list[tuple]]:
    par_depute: dict[Any, list[tuple]] = defaultdict(list)
    for r in mandats.itertuples(index=False):
        par_depute[r.depute_id].append((r.date_debut, r.date_fin, r.groupe_ref))
    return par_depute


def groupe_de(mandats: list[tuple], date: pd.Timestamp) -> str | None:
    en_cours = [(d, g) for d, f, g in mandats if d <= date and (pd.isna(f) or date <= f)]
    return max(en_cours)[1] if en_cours else None


def auteurs_amendements(
    scrutins: pd.DataFrame, deputes: pd.DataFrame, mandats: pd.DataFrame
) -> pd.DataFrame:
    m = scrutins["titre"].fillna("").str.extract(RE_AUTEUR)
    idx_mandats = groupes_a_date(mandats)
    deputes = deputes.assign(
        n_nom=normaliser(deputes["nom"]), n_prenom=normaliser(deputes["prenom"])
    )
    index_noms: dict[Any, list[tuple[Any, Any]]] = defaultdict(list)
    for r in deputes.itertuples(index=False):
        index_noms[r.n_nom].append((r.id, r.civ))
        index_noms[f"{r.n_prenom} {r.n_nom}"].append((r.id, r.civ))

    auteur_id: list[str | None] = []
    auteur_groupe: list[str | None] = []
    noms = normaliser(m["nom"])
    for civ, nom, date in zip(m["civ"], noms, scrutins["date_scrutin"], strict=True):
        trouve: str | None = None
        if isinstance(civ, str):
            mots = nom.split(" ")
            for k in range(min(4, len(mots)), 0, -1):
                cands = {
                    i
                    for i, c in index_noms.get(" ".join(mots[:k]), [])
                    if c == civ and groupe_de(idx_mandats.get(i, []), date)
                }
                if cands:
                    trouve = cands.pop() if len(cands) == 1 else None
                    break
        auteur_id.append(trouve)
        auteur_groupe.append(groupe_de(idx_mandats.get(trouve, []), date) if trouve else None)

    auteur_type = pd.Series(None, index=m.index, dtype="object").case_when(
        [
            (pd.Series(auteur_id, index=m.index).notna(), "depute"),
            (m["gouv"].notna(), "gouvernement"),
            (m["com"].notna(), "commission"),
        ]
    )
    return pd.DataFrame(
        {
            "scrutin_uid": scrutins["scrutin_uid"].to_numpy(),
            "auteur_type": auteur_type.to_numpy(),
            "auteur_id": auteur_id,
            "auteur_groupe": auteur_groupe,
        }
    )


def demandeurs(scrutins: pd.DataFrame, groupes: pd.DataFrame) -> pd.DataFrame:
    g = list(
        zip(
            groupes["id"],
            groupes["legislature"],
            groupes["dateDebut"],
            groupes["dateFin"],
            normaliser(groupes["libelle"]),
            strict=True,
        )
    )
    cites = scrutins["demandeur"].fillna("").str.findall(r'"([^"]+)"')
    uniques = pd.Series(sorted({c for cs in cites for c in cs}), dtype="object")
    norm = dict(zip(uniques, normaliser(uniques), strict=True))
    groupe: list[str | None] = []
    for cs, date, leg in zip(cites, scrutins["date_scrutin"], scrutins["legislature"], strict=True):
        trouve = None
        for cite in (norm[c] for c in cs):
            trouve = next(
                (
                    i
                    for i, lg, debut, fin, lib in g
                    if lg == leg
                    and debut <= date
                    and (pd.isna(fin) or date <= fin)
                    and (lib.startswith(cite) or cite.startswith(lib))
                ),
                None,
            )
            if trouve:
                break
        groupe.append(trouve)
    t = normaliser(scrutins["demandeur"])
    type_ = np.select(
        [
            pd.Series(groupe, index=scrutins.index).notna(),
            t.str.contains("seance"),
            t.str.contains("conference"),
            t.str.contains("gouvernement"),
            t.str.contains("commission"),
        ],
        ["groupe", "seance", "conference_presidents", "gouvernement", "commission"],
        default="autre",
    )
    return pd.DataFrame(
        {
            "scrutin_uid": scrutins["scrutin_uid"],
            "demandeur_type": type_,
            "demandeur_groupe": groupe,
        }
    )


def soutiens_a_date(dates: pd.Series) -> pd.Series:
    gouv = referentiel("gouvernements.csv")
    debut = pd.to_datetime(gouv["date_debut"]).to_numpy()
    fin = pd.to_datetime(gouv["date_fin"].fillna("2100-01-01")).to_numpy()
    d = dates.to_numpy()[:, None]
    actif = (d >= debut) & (d <= fin)
    refs = gouv["gouvernement_ref"].to_numpy()[actif.argmax(axis=1)]
    return pd.Series(refs, index=dates.index).where(actif.any(axis=1))


def fenetres(
    con: duckdb.DuckDBPyConnection,
    jour_table: str,
    cles: list[str],
    valeurs: list[str],
    cibles: str,
    prefixe: str,
) -> pd.DataFrame:
    # Cumul inclusif par jour, lu par ASOF sur le dernier jour < date cible : strictement avant
    cle_join = " AND ".join(f"t.{c} = {{a}}.{c}" for c in cles)
    cum = ", ".join(
        f"sum({v}) OVER (PARTITION BY {', '.join(cles)} ORDER BY jour) AS {v}_cum" for v in valeurs
    )
    con.execute(
        f"CREATE OR REPLACE TEMP TABLE cum AS "
        f"SELECT {', '.join(cles)}, jour, {cum} FROM {jour_table}"
    )
    select = [f"t.{c}" for c in cles] + ["t.jour"]
    joins = ["ASOF LEFT JOIN cum a ON " + cle_join.format(a="a") + " AND t.jour > a.jour"]
    for nom, jours in FENETRES_JOURS.items():
        if jours is None:
            select += [f"coalesce(a.{v}_cum, 0) AS {prefixe}{v}_{nom}" for v in valeurs]
        else:
            al = f"o{jours}"
            joins.append(
                f"ASOF LEFT JOIN cum {al} ON "
                + cle_join.format(a=al)
                + f" AND t.jour - INTERVAL {jours} DAY > {al}.jour"
            )
            select += [
                f"coalesce(a.{v}_cum, 0) - coalesce({al}.{v}_cum, 0) AS {prefixe}{v}_{nom}"
                for v in valeurs
            ]
    return con.execute(f"SELECT {', '.join(select)} FROM {cibles} t {' '.join(joins)}").df()


def dissidence_par(con: duckdb.DuckDBPyConnection, cles: list[str], prefixe: str) -> pd.DataFrame:
    k = ", ".join(cles)
    non_nul = " AND ".join(f"{c} IS NOT NULL" for c in cles)
    con.execute(
        f"CREATE OR REPLACE TEMP TABLE d_jour AS SELECT {k}, date_scrutin::DATE AS jour, "
        f"count(*) AS n, sum(dissident) AS k FROM hist WHERE {non_nul} GROUP BY ALL"
    )
    con.execute(
        f"CREATE OR REPLACE TEMP TABLE d_cib AS "
        f"SELECT DISTINCT {k}, date_scrutin::DATE AS jour FROM labels WHERE {non_nul}"
    )
    return fenetres(con, "d_jour", cles, ["n", "k"], "d_cib", prefixe)


def historiques(labels: pd.DataFrame) -> dict[str, pd.DataFrame]:
    con = duckdb.connect()
    hist = labels[labels["motif_exclusion"].isna() | labels["motif_exclusion"].eq("delegation")]
    con.register("hist", hist)
    con.register("labels", labels)
    dep = dissidence_par(con, ["depute_id"], "")
    par_cle = {
        "groupe_dissidence": dissidence_par(con, ["groupe_ref"], "gd_"),
        "depute_texte": dissidence_par(con, ["depute_id", "texte_cle"], "dt_"),
        "groupe_texte": dissidence_par(con, ["groupe_ref", "texte_cle"], "gt_"),
        "depute_initiateur": dissidence_par(con, ["depute_id", "initiateur_groupe"], "di_"),
        "depute_theme": dissidence_par(con, ["depute_id", "theme"], "dth_"),
    }

    # Indice d'accord Hix-Noury-Roland à 3 options : AI = 1.5 * part_majoritaire - 0.5
    con.execute(
        "CREATE TEMP TABLE grp_jour AS SELECT groupe_ref, jour, count(*) AS n, sum(ai) AS ai FROM ("
        " SELECT DISTINCT scrutin_uid, groupe_ref, date_scrutin::DATE AS jour,"
        " 1.5 * part_majoritaire - 0.5 AS ai FROM labels WHERE NOT egalite) GROUP BY ALL"
    )
    con.execute(
        "CREATE TEMP TABLE cib_grp AS "
        "SELECT DISTINCT groupe_ref, date_scrutin::DATE AS jour FROM labels"
    )
    grp = fenetres(con, "grp_jour", ["groupe_ref"], ["n", "ai"], "cib_grp", "grp_")

    con.execute(
        "CREATE TEMP TABLE pos AS "
        "SELECT DISTINCT scrutin_uid, groupe_ref AS autre, position_groupe "
        "FROM labels WHERE NOT egalite"
    )
    con.execute(
        "CREATE TEMP TABLE prox_jour AS SELECT h.depute_id, p.autre, h.date_scrutin::DATE AS jour, "
        "count(*) AS n, sum((h.vote = p.position_groupe)::INT) AS acc "
        "FROM hist h JOIN pos p USING (scrutin_uid) GROUP BY ALL"
    )
    con.register(
        "cib_prox_df",
        labels.loc[
            labels["initiateur_groupe"].notna(), ["depute_id", "initiateur_groupe", "date_scrutin"]
        ].drop_duplicates(),
    )
    con.execute(
        "CREATE TEMP TABLE cib_prox AS SELECT DISTINCT depute_id, initiateur_groupe AS autre, "
        "date_scrutin::DATE AS jour FROM cib_prox_df"
    )
    prox = fenetres(con, "prox_jour", ["depute_id", "autre"], ["n", "acc"], "cib_prox", "prox_")
    return {"depute": dep, "groupe": grp, "proximite": prox} | par_cle


def construire_variables(
    labels: pd.DataFrame,
    scrutins: pd.DataFrame,
    groupes: pd.DataFrame,
    deputes: pd.DataFrame,
    mandats: pd.DataFrame,
    themes: pd.DataFrame | None = None,
) -> pd.DataFrame:
    sc = (
        scrutins.assign(type_vote=type_vote(scrutins["titre"]))
        .merge(auteurs_amendements(scrutins, deputes, mandats), on="scrutin_uid")
        .merge(demandeurs(scrutins, groupes), on="scrutin_uid")
    )
    est_depute = sc["auteur_type"].eq("depute")
    sc["initiateur_groupe"] = sc["auteur_groupe"].where(est_depute, sc["demandeur_groupe"])
    sc["initiateur_type"] = np.select(
        [est_depute & sc["auteur_groupe"].notna(), sc["auteur_type"].notna()],
        ["depute", sc["auteur_type"].astype(str)],
        default=sc["demandeur_type"],
    )
    sc["gouvernement_ref"] = soutiens_a_date(sc["date_scrutin"])
    sc["texte_cle"] = texte_cle(sc["titre"])
    titre = normaliser(sc["titre"])
    sc["amendements_identiques"] = titre.str.contains("amendements identiques").astype("int8")
    sc["amendement_suppression"] = titre.str.contains("de suppression").astype("int8")
    if themes is not None:
        sc = sc.merge(themes, on="scrutin_uid", how="left")
    else:
        sc["theme"] = None

    cols_sc = ["scrutin_uid", "type_vote", "code_type_vote", "initiateur_type"]
    cols_sc += ["initiateur_groupe", "auteur_id", "gouvernement_ref", "theme", "texte_cle"]
    cols_sc += ["amendements_identiques", "amendement_suppression"]
    df = labels.merge(sc[cols_sc], on="scrutin_uid", how="left")

    blocs = referentiel("blocs.csv").set_index("groupe_ref")["bloc"]
    soutiens = referentiel("soutiens.csv")
    cle_soutien = set(zip(soutiens["gouvernement_ref"], soutiens["groupe_ref"], strict=True))
    soutient = pd.Series(
        [
            (g, r) in cle_soutien
            for g, r in zip(df["gouvernement_ref"], df["groupe_ref"], strict=True)
        ],
        index=df.index,
    )
    soutient_init = pd.Series(
        [
            (g, r) in cle_soutien
            for g, r in zip(df["gouvernement_ref"], df["initiateur_groupe"], strict=True)
        ],
        index=df.index,
    )
    df["bloc_depute"] = df["groupe_ref"].map(blocs)
    df["soutien_gouv_depute"] = soutient.astype("int8")
    df["est_auteur"] = df["depute_id"].eq(df["auteur_id"]).astype("int8")
    bloc_init = df["initiateur_groupe"].map(blocs)
    df["relation_initiateur"] = np.select(
        [
            df["initiateur_type"].eq("gouvernement") & soutient,
            df["initiateur_type"].eq("gouvernement"),
            df["initiateur_groupe"].isna(),
            df["initiateur_groupe"].eq(df["groupe_ref"]),
            (bloc_init.eq(df["bloc_depute"]) & ~bloc_init.isin(["divers", "aucun"]))
            | (soutient & soutient_init),
        ],
        ["allie", "oppose", "inconnu", "meme_groupe", "allie"],
        default="oppose",
    )

    h = historiques(df)
    df["jour"] = df["date_scrutin"].dt.normalize().astype("datetime64[ns]")
    for t in h.values():
        t["jour"] = pd.to_datetime(t["jour"]).astype("datetime64[ns]")
    df = (
        df.merge(h["depute"], on=["depute_id", "jour"], how="left")
        .merge(h["groupe"], on=["groupe_ref", "jour"], how="left")
        .merge(
            h["proximite"].rename(columns={"autre": "initiateur_groupe"}),
            on=["depute_id", "initiateur_groupe", "jour"],
            how="left",
        )
    )
    a_garder = {
        "groupe_dissidence": (["groupe_ref"], "gd_", "90j"),
        "depute_texte": (["depute_id", "texte_cle"], "dt_", "total"),
        "groupe_texte": (["groupe_ref", "texte_cle"], "gt_", "total"),
        "depute_initiateur": (["depute_id", "initiateur_groupe"], "di_", "total"),
        "depute_theme": (["depute_id", "theme"], "dth_", "total"),
    }
    for nom, (cles_h, pre, fen) in a_garder.items():
        cols = [f"{pre}n_{fen}", f"{pre}k_{fen}"]
        df = df.merge(h[nom][[*cles_h, "jour", *cols]], on=[*cles_h, "jour"], how="left")
        df[f"{pre}taux"] = df[cols[1]] / df[cols[0]].replace(0, np.nan)
        df[f"{pre}n"] = df[cols[0]].fillna(0)
    df["taux_dissidence_groupe_90j"] = df["gd_taux"]
    df["taux_dissidence_depute_texte"] = df["dt_taux"]
    df["n_votes_depute_texte"] = df["dt_n"]
    df["taux_dissidence_groupe_texte"] = df["gt_taux"]
    df["taux_dissidence_depute_initiateur"] = df["di_taux"]
    df["n_votes_depute_initiateur"] = df["di_n"]
    df["taux_dissidence_depute_theme"] = df["dth_taux"]
    for f in FENETRES_JOURS:
        df[f"taux_dissidence_depute_{f}"] = df[f"k_{f}"] / df[f"n_{f}"].replace(0, np.nan)
    df["n_votes_depute_90j"] = df["n_90j"]
    df["n_votes_depute_total"] = df["n_total"]
    df["tendance_dissidence"] = df["taux_dissidence_depute_30j"] - df["taux_dissidence_depute_180j"]
    df["cohesion_groupe_90j"] = df["grp_ai_90j"] / df["grp_n_90j"].replace(0, np.nan)
    df["proximite_initiateur_90j"] = df["prox_acc_90j"] / df["prox_n_90j"].replace(0, np.nan)
    df["n_proximite_initiateur_90j"] = df["prox_n_90j"].fillna(0)
    for c in CATEGORIELLES:
        df[c] = df[c].astype("category")

    cles = ["scrutin_uid", "depute_id", "groupe_ref", "date_scrutin", "legislature"]
    cles += ["dissident", "exclu", "motif_exclusion"]
    return df[cles + FEATURES]


def charger_themes(hemi: Path) -> pd.DataFrame | None:
    if not (hemi / "scrutins.parquet").exists():
        return None
    return (
        duckdb.connect()
        .execute(
            f"SELECT s.scrutin_uid, any_value(t.categorie) AS theme "
            f"FROM '{hemi / 'scrutins.parquet'}' s "
            f"JOIN '{hemi / 'themes.parquet'}' t USING (dossier_ref) "
            f"GROUP BY 1"
        )
        .df()
    )


def main(an: Path, hemi: Path, labels_path: Path, sortie: Path) -> None:
    lire = lambda n: pd.read_parquet(an / f"{n}.parquet")  # noqa: E731
    df = construire_variables(
        pd.read_parquet(labels_path),
        lire("scrutins"),
        lire("groupes"),
        lire("deputes"),
        lire("mandats_groupe"),
        charger_themes(hemi),
    )
    sortie.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(sortie, index=False, compression="zstd")
    print(f"{len(df):,} lignes x {len(FEATURES)} variables -> {sortie}\n")
    print("Taux de valeurs manquantes :")
    print(df[FEATURES].isna().mean().round(3).to_string(), "\n")
    print(df["relation_initiateur"].value_counts(normalize=True).round(3).to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Variables connues avant le scrutin")
    parser.add_argument("--an", type=Path, default=Path("data/an"))
    parser.add_argument("--hemi", type=Path, default=Path("data/raw"))
    parser.add_argument("--labels", type=Path, default=Path("data/processed/labels.parquet"))
    parser.add_argument("--sortie", type=Path, default=Path("data/processed/variables.parquet"))
    args = parser.parse_args()
    main(args.an, args.hemi, args.labels, args.sortie)
