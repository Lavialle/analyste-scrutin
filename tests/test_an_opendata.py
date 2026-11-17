import json
import zipfile
from pathlib import Path

from analyste_scrutin.data.an_opendata import as_list, parser_scrutins, votants


def scrutin(uid: str, groupes: list[dict], mise_au_point: dict | None = None) -> dict:
    return {
        "scrutin": {
            "uid": uid,
            "numero": "1",
            "legislature": "16",
            "dateScrutin": "2023-05-10",
            "typeVote": {"codeTypeVote": "SPO", "libelleTypeVote": "x", "typeMajorite": "x"},
            "sort": {"code": "rejeté", "libelle": "x"},
            "titre": "l'amendement n° 1 de M. X",
            "objet": {"libelle": "x", "referenceLegislative": None},
            "demandeur": {"texte": 'Président du groupe "X"'},
            "syntheseVote": {"nombreVotants": 3, "decompte": {"pour": 1, "contre": 2}},
            "ventilationVotes": {"organe": {"groupes": {"groupe": groupes}}},
            "miseAuPoint": mise_au_point,
        }
    }


def test_as_list_normalise_none_dict_et_nulls() -> None:
    assert as_list(None) == []
    assert as_list({"a": 1}) == [{"a": 1}]
    assert as_list([None, {"a": 1}]) == [{"a": 1}]


def test_votants_gere_singulier_pluriel_et_objet_ou_liste() -> None:
    bloc = {
        "pours": {"votant": {"acteurRef": "PA1"}},
        "contre": {"votant": [{"acteurRef": "PA2"}, {"acteurRef": "PA3"}]},
        "abstentions": None,
        "nonVotants": [None, {"votant": {"acteurRef": "PA4"}}],
    }
    assert sorted((p, v["acteurRef"]) for p, v in votants(bloc)) == [
        ("contre", "PA2"),
        ("contre", "PA3"),
        ("non_votant", "PA4"),
        ("pour", "PA1"),
    ]


def test_parser_scrutins(tmp_path: Path) -> None:
    groupe = {
        "organeRef": "PO1",
        "nombreMembresGroupe": 3,
        "vote": {
            "positionMajoritaire": "contre",
            "decompteNominatif": {
                "pours": {"votant": {"acteurRef": "PA1", "parDelegation": "true"}},
                "contres": {"votant": [{"acteurRef": "PA2"}, {"acteurRef": "PA3"}]},
                "nonVotants": None,
            },
        },
    }
    mise = {"pours": None, "contres": {"votant": {"acteurRef": "PA1"}}, "dysfonctionnement": None}
    zip_path = tmp_path / "s.zip"
    with zipfile.ZipFile(zip_path, "w") as z:
        z.writestr("json/V1.json", json.dumps(scrutin("V1", groupe, mise)))

    t = parser_scrutins(zip_path)
    votes = t["votes_nominatifs"].set_index("depute_id")
    assert len(votes) == 3
    assert votes.loc["PA1", "vote"] == "pour" and bool(votes.loc["PA1", "par_delegation"])
    assert not bool(votes.loc["PA2", "par_delegation"])
    assert t["groupes_scrutin"]["position_majoritaire"].tolist() == ["contre"]
    assert t["mises_au_point"][["acteur_ref", "position"]].values.tolist() == [["PA1", "contre"]]
