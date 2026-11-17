import argparse
from pathlib import Path

import pandas as pd

VOTES_EXPRIMES = ["pour", "contre", "abstention"]
MIN_VOTANTS_GROUPE = 2
GROUPE_INCONNU = "PO0"


def corriger_groupe_inconnu(votes: pd.DataFrame, mandats: pd.DataFrame) -> pd.DataFrame:
    inconnus = votes.loc[votes["groupe_ref"].eq(GROUPE_INCONNU), ["depute_id", "date_scrutin"]]
    if inconnus.empty:
        return votes
    cand = inconnus.reset_index().merge(
        mandats[["depute_id", "groupe_ref", "date_debut", "date_fin"]], on="depute_id"
    )
    en_cours = (cand["date_scrutin"] >= cand["date_debut"]) & (
        cand["date_fin"].isna() | (cand["date_scrutin"] <= cand["date_fin"])
    )
    # Changement de groupe le jour même : le mandat le plus récent l'emporte
    corrige = (
        cand[en_cours].sort_values("date_debut").drop_duplicates("index", keep="last")
    ).set_index("index")["groupe_ref"]
    out = votes.copy()
    out.loc[corrige.index, "groupe_ref"] = corrige
    return out


def positions_groupe(votes: pd.DataFrame) -> pd.DataFrame:
    exprimes = votes[votes["vote"].isin(VOTES_EXPRIMES)]
    comptes = (
        pd.crosstab([exprimes["scrutin_uid"], exprimes["groupe_ref"]], exprimes["vote"])
        .reindex(columns=VOTES_EXPRIMES, fill_value=0)
        .rename_axis(columns=None)
    )
    maxi = comptes.max(axis=1)
    n = comptes.sum(axis=1)
    return pd.DataFrame(
        {
            "position_groupe": comptes.idxmax(axis=1),
            "part_majoritaire": maxi / n,
            "n_votants_groupe": n,
            "egalite": comptes.eq(maxi, axis=0).sum(axis=1) > 1,
        }
    ).reset_index()


def construire_labels(
    votes: pd.DataFrame,
    scrutins: pd.DataFrame,
    groupes: pd.DataFrame,
    mandats: pd.DataFrame,
    groupes_scrutin: pd.DataFrame,
    mises_au_point: pd.DataFrame,
) -> pd.DataFrame:
    congres = scrutins.loc[scrutins["lieu_vote"].eq("Congrès"), "scrutin_uid"]
    votes = votes[~votes["scrutin_uid"].isin(congres)]
    votes = corriger_groupe_inconnu(votes, mandats)

    labels = (
        votes[votes["vote"].isin(VOTES_EXPRIMES)]
        .merge(positions_groupe(votes), on=["scrutin_uid", "groupe_ref"], how="left")
        .merge(
            groupes_scrutin[["scrutin_uid", "groupe_ref", "position_majoritaire"]].rename(
                columns={"position_majoritaire": "position_officielle"}
            ),
            on=["scrutin_uid", "groupe_ref"],
            how="left",
        )
        .merge(
            mises_au_point.drop_duplicates(["scrutin_uid", "acteur_ref"])[
                ["scrutin_uid", "acteur_ref", "position"]
            ].rename(columns={"acteur_ref": "depute_id", "position": "mise_au_point"}),
            on=["scrutin_uid", "depute_id"],
            how="left",
        )
    )

    non_inscrits = groupes.loc[
        groupes["libelleAbrev"].eq("NI") | groupes["libelleAbrege"].eq("NI"), "id"
    ]
    labels["motif_exclusion"] = pd.Series(None, index=labels.index, dtype="object").case_when(
        [
            (labels["groupe_ref"].eq(GROUPE_INCONNU), "groupe_inconnu"),
            (labels["groupe_ref"].isin(non_inscrits), "non_inscrit"),
            (labels["egalite"].fillna(False).astype(bool), "egalite_groupe"),
            (labels["n_votants_groupe"] < MIN_VOTANTS_GROUPE, "groupe_trop_petit"),
            (labels["par_delegation"].astype(bool), "delegation"),
        ]
    )
    labels["exclu"] = labels["motif_exclusion"].notna()
    # Abstention face à un groupe pour ou contre = dissidence (convention à citer au rapport)
    labels["dissident"] = labels["vote"].ne(labels["position_groupe"]).astype("int8")
    return labels


def _loyaute(labels: pd.DataFrame, avec_delegations: bool) -> tuple[pd.Series, pd.Series]:
    garde = ~labels["exclu"]
    if avec_delegations:
        garde |= labels["motif_exclusion"].eq("delegation")
    return 1 - labels.loc[garde, "dissident"], garde


def taux_loyaute(labels: pd.DataFrame, avec_delegations: bool = True) -> float:
    return float(_loyaute(labels, avec_delegations)[0].mean())


def taux_loyaute_par(
    labels: pd.DataFrame, par: list[str], avec_delegations: bool = True
) -> pd.Series:
    loyal, garde = _loyaute(labels, avec_delegations)
    return loyal.groupby([labels.loc[garde, c] for c in par]).mean()


def charger(dossier: Path) -> dict[str, pd.DataFrame]:
    noms = ["votes_nominatifs", "scrutins", "groupes", "mandats_groupe"]
    noms += ["groupes_scrutin", "mises_au_point"]
    return {n: pd.read_parquet(dossier / f"{n}.parquet") for n in noms}


def main(entree: Path, sortie: Path) -> None:
    t = charger(entree)
    labels = construire_labels(
        t["votes_nominatifs"],
        t["scrutins"],
        t["groupes"],
        t["mandats_groupe"],
        t["groupes_scrutin"],
        t["mises_au_point"],
    )
    sortie.parent.mkdir(parents=True, exist_ok=True)
    labels.to_parquet(sortie, index=False, compression="zstd")

    print(f"{len(labels):,} votes exprimés -> {sortie}")
    print(labels["motif_exclusion"].value_counts(dropna=False).to_string(), "\n")
    entrainement = labels[~labels["exclu"]]
    print("Prévalence de la dissidence (hors exclus) :")
    print(entrainement.groupby("legislature")["dissident"].mean().round(4).to_string(), "\n")
    print("Loyauté (délégations incluses, référence Datan ~95 %) :")
    print(taux_loyaute_par(labels, ["legislature"]).round(4).to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Label de dissidence par vote exprimé")
    parser.add_argument("--entree", type=Path, default=Path("data/an"))
    parser.add_argument("--sortie", type=Path, default=Path("data/processed/labels.parquet"))
    args = parser.parse_args()
    main(args.entree, args.sortie)
