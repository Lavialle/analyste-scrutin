import json

import pytest
from synthetique import RN

from analyste_scrutin.agent.outils import Outils


def test_sorties_serialisables_en_json(outils: Outils) -> None:
    for r in [
        outils.surprises("S3"),
        outils.scrutin("S3"),
        outils.historique_depute("A"),
        outils.mises_au_point("S3"),
        outils.votes_similaires("S3"),
        outils.cohesion_groupe(RN, "S3"),
    ]:
        json.dumps(r)
        assert "erreur" not in r


def test_surprises_classees_et_attendus_par_groupe(outils: Outils) -> None:
    r = outils.surprises("S3", n=2)
    votes = r["votes_les_plus_surprenants"]
    assert [v["depute_id"] for v in votes] == ["B", "A"]
    assert votes[0]["mise_au_point"] == "contre"
    rn = next(g for g in r["groupes"] if g["groupe_ref"] == RN)
    assert rn["dissidents_observes"] == 2 and rn["dissidents_attendus"] == pytest.approx(0.2)


def test_erreurs_explicites(outils: Outils) -> None:
    assert "erreur" in outils.surprises("INCONNU")
    assert "erreur" in outils.historique_depute("INCONNU")
    assert "erreur" in outils.votes_similaires("S0")


def test_historique_s_arrete_avant_la_date(outils: Outils) -> None:
    r = outils.historique_depute("A", jusqu_au="2025-03-03")
    assert r["dissidences"] == 1 and r["votes_etiquetes"] == 3
    assert [d["scrutin_uid"] for d in r["dernieres_dissidences"]] == ["S1"]


def test_votes_similaires_meme_texte_et_recidive(outils: Outils) -> None:
    r = outils.votes_similaires("S3")
    assert {s["scrutin_uid"] for s in r["autres_scrutins_du_texte"]} == {"S1", "S2"}
    recidive = {
        d["depute_id"]: d["dissidences_sur_le_texte"]
        for d in r["dissidents_surprenants_sur_le_texte"]
    }
    assert recidive == {"A": 1, "B": 0}


def test_cohesion_compare_au_passe(outils: Outils) -> None:
    r = outils.cohesion_groupe(RN, "S3")
    assert r["groupe"] == "RN" and r["dissidents"] == 2
    assert r["indice_accord"] == pytest.approx(0.0)
    assert r["scrutins_90j"] == 3
    assert {d["depute_id"] for d in r["liste_des_dissidents"]} == {"A", "B"}
