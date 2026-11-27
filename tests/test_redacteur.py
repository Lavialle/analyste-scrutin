import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from google.genai import types
from synthetique import RN

from analyste_scrutin.agent.outils import Outils
from analyste_scrutin.redacteur.consignes import CONSIGNE_LORA, exemple_chat
from analyste_scrutin.redacteur.dataset import Generateur, controles, en_eval, separer
from analyste_scrutin.redacteur.faits import cas_alliance, construire_faits, est_fronde


def test_faits_erreur_de_vote_et_vote_attendu(outils: Outils) -> None:
    faits = construire_faits(outils, "S3")
    assert faits is not None
    assert faits["scrutin"]["uid"] == "S3" and faits["scrutin"]["date"] == "2025-03-03"
    erreur = faits["cas"][0]
    assert erreur["type"] == "erreur_de_vote" and erreur["deputes"] == ["M. Ben X"]
    assert any("mise au point" in e for e in erreur["elements"])
    # La mise au point couvre B : il n'est pas repris en dissidence isolée
    assert all(
        c["type"] != "dissidence_isolee" or c["deputes"] != ["M. Ben X"] for c in faits["cas"]
    )


def test_faits_absents_sans_surprise(outils: Outils) -> None:
    assert construire_faits(outils, "S0") is None
    assert construire_faits(outils, "INCONNU") is None


def test_fronde_exige_plusieurs_dissidents_et_un_ecart_a_l_attendu() -> None:
    g = {"dissidents_observes": 16, "dissidents_attendus": 0.1}
    assert est_fronde(g)
    assert not est_fronde(g | {"dissidents_observes": 2})
    assert not est_fronde(g | {"dissidents_attendus": 8.0})


def test_alliance_gauche_et_extreme_droite_contre_le_centre() -> None:
    positions = [
        {"groupe": "LFI", "bloc": "gauche", "position": "contre"},
        {"groupe": "SOC", "bloc": "gauche", "position": "contre"},
        {"groupe": "RN", "bloc": "extreme_droite", "position": "contre"},
        {"groupe": "EPR", "bloc": "centre", "position": "pour"},
    ]
    [cas] = cas_alliance(positions)
    assert cas["type"] == "alliance_inhabituelle" and cas["vote"] == "contre"
    positions[1]["position"] = "pour"
    assert cas_alliance(positions) == []


def test_controles_de_forme() -> None:
    note = "Titre\n" + "mot " * 120
    assert controles(note) == []
    assert controles(note + " le vrai vote") == ["contient « vrai vote »"]
    assert controles("trop court") == ["2 mots"]


def test_separation_stable_par_scrutin(tmp_path: Path) -> None:
    exemples = [
        {"uid": f"S{i}", "faits": {"scrutin": {"uid": f"S{i}"}}, "note": "n", "garde": i % 3 > 0}
        for i in range(200)
    ]
    brut = tmp_path / "brut.jsonl"
    brut.write_text("".join(json.dumps(e) + "\n" for e in exemples))
    tailles = separer(brut, tmp_path)
    gardes = [e for e in exemples if e["garde"]]
    assert tailles["train"] + tailles["eval"] == len(gardes)
    assert 0 < tailles["eval"] < tailles["train"]
    eval_uids = {json.loads(ligne)["uid"] for ligne in (tmp_path / "eval.jsonl").open()}
    assert eval_uids == {e["uid"] for e in gardes if en_eval(e["uid"])}


def reponse(texte: str) -> types.GenerateContentResponse:
    contenu = types.Content(role="model", parts=[types.Part.from_text(text=texte)])
    return types.GenerateContentResponse(candidates=[types.Candidate(content=contenu)])


def test_exemple_garde_seulement_si_juge_fidele_et_forme_correcte() -> None:
    note = "Fronde au RN\n" + "mot " * 120
    faits = {"scrutin": {"uid": "S1"}, "cas": [{"type": "fronde_collective", "groupe": RN}]}

    def generateur(verdict: dict[str, Any]) -> Generateur:
        file = [reponse(note), reponse(json.dumps(verdict))]
        client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **_: file.pop(0)))
        return Generateur(client)

    fidele = {"faits_absents": [], "contresens": [], "fidele": True}
    infidele = {"faits_absents": ["Marine"], "contresens": [], "fidele": False}
    assert generateur(fidele).exemple(faits)["garde"]
    assert not generateur(infidele).exemple(faits)["garde"]


def test_exemple_chat_consigne_courte() -> None:
    ex = exemple_chat({"scrutin": {"uid": "S1"}}, "note")
    assert ex["messages"][0]["content"].startswith(CONSIGNE_LORA)
    assert ex["messages"][1] == {"role": "assistant", "content": "note"}


def test_reessaie_apres_un_429(monkeypatch: Any) -> None:
    from google.genai import errors

    import analyste_scrutin.redacteur.dataset as module

    monkeypatch.setattr(module.time, "sleep", lambda _: None)
    appels = []

    def generate_content(**_: Any) -> types.GenerateContentResponse:
        appels.append(1)
        if len(appels) == 1:
            raise errors.ClientError(429, {"error": {"message": "quota"}})
        return reponse("note")

    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    assert Generateur(client).ecrire_note({"scrutin": {"uid": "S1"}}) == "note"
    assert len(appels) == 2


def test_barriere_2_le_lora_doit_battre_la_base_et_le_plancher() -> None:
    from analyste_scrutin.redacteur.evaluation import barriere_2, faits_de, noter, synthese

    faits = {"scrutin": {"uid": "S1"}, "cas": [{"type": "fronde_collective"}]}
    exemples = [exemple_chat(faits, "note") | {"uid": f"S{i}"} for i in range(4)]
    assert faits_de(exemples[0]) == faits
    bonne = "Titre\n" + "mot " * 120
    notes = [{"base": "trop court", "lora": bonne} for _ in exemples]

    def juge(f: dict[str, Any], note: str) -> dict[str, Any]:
        return {"fidele": note == bonne}

    m = synthese(noter(exemples, notes, juge))
    assert m["lora_taux_garde"] == 1 and m["base_taux_garde"] == 0 and m["n_eval"] == 4
    assert barriere_2(m)
    assert not barriere_2(m | {"base_taux_garde": 1.0})
    assert not barriere_2(m | {"lora_taux_garde": 0.5, "base_taux_garde": 0.2})


def test_generation_s_arrete_au_premier_403(tmp_path: Path, monkeypatch: Any) -> None:
    import pytest
    from google.genai import errors

    import analyste_scrutin.redacteur.dataset as module

    appels = []

    class Refus:
        def exemple(self, faits: dict[str, Any]) -> dict[str, Any]:
            appels.append(1)
            raise errors.ClientError(403, {"error": {"message": "billing"}})

    monkeypatch.setattr(module, "Generateur", Refus)
    faits = [{"scrutin": {"uid": f"S{i}"}} for i in range(20)]
    with pytest.raises(SystemExit):
        module.generer(faits, tmp_path / "brut.jsonl", limite=20, workers=1)
    assert len(appels) == 1
