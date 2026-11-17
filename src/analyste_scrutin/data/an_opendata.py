import argparse
import json
import urllib.error
import urllib.request
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pandas as pd

BASE_URL = "https://data.assemblee-nationale.fr/static/openData/repository"
URL_SCRUTINS = BASE_URL + "/{leg}/loi/scrutins/Scrutins.json.zip"
URL_AMO = (
    BASE_URL + "/{leg}/amo/deputes_senateurs_ministres_legislature/"
    "AMO20_dep_sen_min_tous_mandats_et_organes.json.zip"
)

# Le JSON alterne singulier et pluriel selon les scrutins
POSITIONS = {
    "pours": "pour",
    "pour": "pour",
    "contres": "contre",
    "contre": "contre",
    "abstentions": "abstention",
    "abstention": "abstention",
    "nonVotants": "non_votant",
    "nonVotant": "non_votant",
    "nonVotantsVolontaires": "non_votant_volontaire",
}

Colonnes = dict[str, list[Any]]


def as_list(x: Any) -> list[Any]:
    if x is None:
        return []
    if isinstance(x, list):
        return [i for i in x if i is not None]
    return [x]


def votants(bloc: dict[str, Any] | None) -> Iterator[tuple[str, dict[str, Any]]]:
    for cle, position in POSITIONS.items():
        for sous_bloc in as_list((bloc or {}).get(cle)):
            for votant in as_list(sous_bloc.get("votant")):
                yield position, votant


def telecharger(url: str, dest: Path) -> Path:
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".part")
        # Le serveur de l'AN coupe parfois les transferts en cours de route
        for essai in range(3):
            try:
                urllib.request.urlretrieve(url, tmp)
                break
            except urllib.error.ContentTooShortError:
                if essai == 2:
                    raise
        tmp.rename(dest)
    return dest


def parser_scrutins(zip_path: Path) -> dict[str, pd.DataFrame]:
    scrutins: Colonnes = defaultdict(list)
    groupes: Colonnes = defaultdict(list)
    votes: Colonnes = defaultdict(list)
    mises: Colonnes = defaultdict(list)

    with zipfile.ZipFile(zip_path) as z:
        for nom in z.namelist():
            if not nom.endswith(".json"):
                continue
            s = json.loads(z.read(nom))["scrutin"]
            uid = s["uid"]
            synthese = s["syntheseVote"]
            decompte = synthese["decompte"]
            ligne = {
                "scrutin_uid": uid,
                "numero": int(s["numero"]),
                "legislature": int(s["legislature"]),
                "date_scrutin": s["dateScrutin"],
                "quantieme_jour_seance": s.get("quantiemeJourSeance"),
                "seance_ref": s.get("seanceRef"),
                # "Congrès" : vote commun avec les sénateurs (révision constitutionnelle)
                "lieu_vote": s.get("lieuVote"),
                "session_ref": s.get("sessionRef"),
                "code_type_vote": s["typeVote"]["codeTypeVote"],
                "libelle_type_vote": s["typeVote"]["libelleTypeVote"],
                "type_majorite": s["typeVote"]["typeMajorite"],
                "sort_code": s["sort"]["code"],
                "sort_libelle": s["sort"]["libelle"],
                "titre": s["titre"],
                "objet_libelle": s["objet"]["libelle"],
                "dossier_ref": (s["objet"].get("dossierLegislatif") or None),
                "demandeur": (s.get("demandeur") or {}).get("texte"),
                "nombre_votants": synthese.get("nombreVotants"),
                "suffrages_exprimes": synthese.get("suffragesExprimes"),
                "suffrage_requis": synthese.get("nbrSuffragesRequis"),
                "non_votants": decompte.get("nonVotants"),
                "pour": decompte.get("pour"),
                "contre": decompte.get("contre"),
                "abstentions": decompte.get("abstentions"),
                "non_votants_volontaires": decompte.get("nonVotantsVolontaires"),
            }
            for k, v in ligne.items():
                scrutins[k].append(v)

            for g in as_list(s["ventilationVotes"]["organe"]["groupes"]["groupe"]):
                groupes["scrutin_uid"].append(uid)
                groupes["groupe_ref"].append(g["organeRef"])
                groupes["nombre_membres"].append(g.get("nombreMembresGroupe"))
                groupes["position_majoritaire"].append(g["vote"]["positionMajoritaire"])
                for position, v in votants(g["vote"].get("decompteNominatif")):
                    votes["scrutin_uid"].append(uid)
                    votes["numero_scrutin"].append(ligne["numero"])
                    votes["date_scrutin"].append(ligne["date_scrutin"])
                    votes["groupe_ref"].append(g["organeRef"])
                    votes["depute_id"].append(v["acteurRef"])
                    votes["mandat_ref"].append(v.get("mandatRef"))
                    votes["vote"].append(position)
                    votes["par_delegation"].append(v.get("parDelegation") == "true")
                    votes["cause_non_vote"].append(v.get("causePositionVote"))

            map_ = s.get("miseAuPoint") or {}
            for dysfonctionnement, bloc in ((False, map_), (True, map_.get("dysfonctionnement"))):
                for position, v in votants(bloc):
                    mises["scrutin_uid"].append(uid)
                    mises["acteur_ref"].append(v["acteurRef"])
                    mises["mandat_ref"].append(v.get("mandatRef"))
                    mises["position"].append(position)
                    mises["dysfonctionnement"].append(dysfonctionnement)

    df_scrutins = pd.DataFrame(scrutins)
    df_votes = pd.DataFrame(votes)
    df_scrutins["date_scrutin"] = pd.to_datetime(df_scrutins["date_scrutin"])
    df_votes["date_scrutin"] = pd.to_datetime(df_votes["date_scrutin"])
    return {
        "scrutins": df_scrutins,
        "groupes_scrutin": pd.DataFrame(groupes),
        "votes_nominatifs": df_votes,
        "mises_au_point": pd.DataFrame(mises),
    }


def parser_amo(zip_path: Path) -> dict[str, pd.DataFrame]:
    groupes: list[dict[str, Any]] = []
    deputes: list[dict[str, Any]] = []
    mandats: list[dict[str, Any]] = []
    with zipfile.ZipFile(zip_path) as z:
        for nom in z.namelist():
            if "/organe/" in nom:
                o = json.loads(z.read(nom))["organe"]
                if o["codeType"] != "GP":
                    continue
                vimode = o.get("viMoDe") or {}
                groupes.append(
                    {
                        "id": o["uid"],
                        "legislature": int(o["legislature"]),
                        "libelle": o["libelle"],
                        "libelleAbrev": o.get("libelleAbrev"),
                        "libelleAbrege": o.get("libelleAbrege"),
                        "dateDebut": vimode.get("dateDebut"),
                        "dateFin": vimode.get("dateFin"),
                        "positionPolitique": o.get("positionPolitique"),
                        "couleurAssociee": o.get("couleurAssociee"),
                    }
                )
            elif "/acteur/" in nom:
                a = json.loads(z.read(nom))["acteur"]
                ident = a["etatCivil"]["ident"]
                deputes.append(
                    {
                        "id": a["uid"]["#text"],
                        "civ": ident.get("civ"),
                        "prenom": ident.get("prenom"),
                        "nom": ident.get("nom"),
                    }
                )
                for m in as_list((a.get("mandats") or {}).get("mandat")):
                    if m.get("typeOrgane") != "GP":
                        continue
                    mandats.append(
                        {
                            "mandat_uid": m["uid"],
                            "depute_id": m["acteurRef"],
                            "groupe_ref": m["organes"]["organeRef"],
                            "legislature": int(m["legislature"]) if m.get("legislature") else None,
                            "date_debut": m.get("dateDebut"),
                            "date_fin": m.get("dateFin"),
                        }
                    )
    df_groupes = pd.DataFrame(groupes)
    for col in ("dateDebut", "dateFin"):
        df_groupes[col] = pd.to_datetime(df_groupes[col])
    df_mandats = pd.DataFrame(mandats)
    for col in ("date_debut", "date_fin"):
        df_mandats[col] = pd.to_datetime(df_mandats[col])
    return {
        "groupes": df_groupes,
        "deputes": pd.DataFrame(deputes),
        "mandats_groupe": df_mandats,
    }


def main(legislatures: list[int], sortie: Path) -> None:
    tables: dict[str, list[pd.DataFrame]] = defaultdict(list)
    for leg in legislatures:
        zips = sortie / "zips"
        z_scr = telecharger(URL_SCRUTINS.format(leg=leg), zips / f"scrutins_{leg}.zip")
        z_amo = telecharger(URL_AMO.format(leg=leg), zips / f"amo20_{leg}.zip")
        for nom, df in (parser_scrutins(z_scr) | parser_amo(z_amo)).items():
            tables[nom].append(df.assign(legislature=leg) if "legislature" not in df else df)

    for nom, dfs in tables.items():
        df = pd.concat(dfs, ignore_index=True)
        if nom == "deputes":
            df = df.drop(columns="legislature").drop_duplicates("id")
        elif nom == "mandats_groupe":
            df = df.drop_duplicates("mandat_uid")
        chemin = sortie / f"{nom}.parquet"
        df.to_parquet(chemin, index=False, compression="zstd")
        print(f"{nom:<18} {len(df):>10,} lignes -> {chemin}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Open data AN -> Parquet (schéma de l'export Hemi)"
    )
    parser.add_argument("--legislatures", type=int, nargs="+", default=[16, 17])
    parser.add_argument("--sortie", type=Path, default=Path("data/an"))
    args = parser.parse_args()
    main(args.legislatures, args.sortie)
