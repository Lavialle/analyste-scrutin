import argparse
import hashlib
import json
import random
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import duckdb
from google.genai import errors, types
from langfuse import get_client, observe

from analyste_scrutin.agent.agent import client_gemini
from analyste_scrutin.agent.outils import Outils
from analyste_scrutin.constants import GEMINI_ORCHESTRATOR_MODEL, GEMINI_TEACHER_MODEL
from analyste_scrutin.redacteur.consignes import CONSIGNE_STYLE, exemple_chat, message_redacteur
from analyste_scrutin.redacteur.faits import SURPRISE_FORTE, construire_faits

# Parts visées par type de cas principal : la classe rare (alignement) reste représentée
QUOTAS = {
    "fronde_collective": 0.3,
    "dissidence_isolee": 0.3,
    "erreur_de_vote": 0.25,
    "alliance_inhabituelle": 0.1,
    "alignement_inattendu": 0.05,
}
MOTS_MIN, MOTS_MAX = 90, 260
INTERDITS = ["vrai vote", "consigne"]
ESSAIS = 6
PART_EVAL = 10  # 1 scrutin sur 10, par hachage de l'uid : stable quand le dataset grossit

SCHEMA_VERDICT = {
    "type": "object",
    "properties": {
        "faits_absents": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Noms, chiffres, dates ou motifs de la note absents du JSON",
        },
        "contresens": {"type": "array", "items": {"type": "string"}},
        "fidele": {"type": "boolean"},
    },
    "required": ["faits_absents", "contresens", "fidele"],
}
CONSIGNE_JUGE = """Tu vérifies une note d'analyste écrite à partir d'un JSON de faits.
Liste tout nom, chiffre, date, motif ou intention présent dans la note mais absent du JSON,
et tout contresens (chiffre déformé, cas mal classé, indice d'accord présenté en pourcentage).
Une reformulation fidèle n'est pas une erreur. « fidele » vaut true seulement si les deux
listes sont vides."""


def candidats(surprises: Path, graine: int) -> list[str]:
    sql = f"""
        SELECT scrutin_uid FROM read_parquet('{surprises}')
        GROUP BY scrutin_uid
        HAVING max(surprise) >= {SURPRISE_FORTE} OR count(mise_au_point) > 0
        ORDER BY hash(scrutin_uid || '{graine}')
    """
    return [r[0] for r in duckdb.connect().execute(sql).fetchall()]


def selectionner(o: Outils, uids: list[str], n: int) -> list[dict[str, Any]]:
    restants = {t: round(n * q) for t, q in QUOTAS.items()}
    choisis: list[dict[str, Any]] = []
    for uid in uids:
        if len(choisis) >= n:
            break
        faits = construire_faits(o, uid)
        if faits and restants[faits["cas"][0]["type"]] > 0:
            restants[faits["cas"][0]["type"]] -= 1
            choisis.append(faits)
    return choisis


def controles(note: str) -> list[str]:
    problemes = [f"contient « {m} »" for m in INTERDITS if m in note.lower()]
    if not MOTS_MIN <= (mots := len(note.split())) <= MOTS_MAX:
        problemes.append(f"{mots} mots")
    return problemes


class Generateur:
    def __init__(self, client: Any | None = None) -> None:
        self.client = client or client_gemini()

    def _appeler(self, **requete: Any) -> types.GenerateContentResponse:
        # 429 (quota par minute, surtout sur le modèle Pro en preview) : attente croissante
        for essai in range(ESSAIS):
            try:
                reponse: types.GenerateContentResponse = self.client.models.generate_content(
                    **requete
                )
                return reponse
            except errors.ClientError as e:
                if e.code != 429 or essai == ESSAIS - 1:
                    raise
                time.sleep(min(90, 10 * 2**essai) + random.random() * 5)
        raise AssertionError("inatteignable")

    @observe(name="professeur", as_type="generation")
    def ecrire_note(self, faits: dict[str, Any]) -> str:
        reponse = self._appeler(
            model=GEMINI_TEACHER_MODEL,
            contents=message_redacteur(faits),
            config=types.GenerateContentConfig(
                system_instruction=CONSIGNE_STYLE,
                thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
            ),
        )
        usage(GEMINI_TEACHER_MODEL, reponse)
        return str(reponse.text or "").strip()

    @observe(name="juge", as_type="generation")
    def juger(self, faits: dict[str, Any], note: str) -> dict[str, Any]:
        reponse = self._appeler(
            model=GEMINI_ORCHESTRATOR_MODEL,
            contents=f"JSON des faits :\n{message_redacteur(faits)}\n\nNote :\n{note}",
            config=types.GenerateContentConfig(
                system_instruction=CONSIGNE_JUGE,
                response_mime_type="application/json",
                response_json_schema=SCHEMA_VERDICT,
                thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
            ),
        )
        usage(GEMINI_ORCHESTRATOR_MODEL, reponse)
        verdict: dict[str, Any] = json.loads(reponse.text or "{}")
        return verdict

    def exemple(self, faits: dict[str, Any]) -> dict[str, Any]:
        note = self.ecrire_note(faits)
        verdict = self.juger(faits, note)
        problemes = controles(note)
        return {
            "uid": faits["scrutin"]["uid"],
            "type": faits["cas"][0]["type"],
            "faits": faits,
            "note": note,
            "verdict": verdict,
            "problemes": problemes,
            "garde": bool(verdict.get("fidele")) and not problemes,
        }


def usage(modele: str, reponse: types.GenerateContentResponse) -> None:
    u = reponse.usage_metadata
    if u:
        get_client().update_current_generation(
            model=modele,
            usage_details={
                "input": u.prompt_token_count or 0,
                "output": (u.candidates_token_count or 0) + (u.thoughts_token_count or 0),
            },
        )


def lire_jsonl(chemin: Path) -> list[dict[str, Any]]:
    if not chemin.exists():
        return []
    return [json.loads(ligne) for ligne in chemin.read_text().splitlines() if ligne.strip()]


def generer(faits: list[dict[str, Any]], brut: Path, limite: int, workers: int) -> None:
    deja = {e["uid"] for e in lire_jsonl(brut)}
    a_faire = [f for f in faits if f["scrutin"]["uid"] not in deja][:limite]
    print(f"{len(deja)} exemples déjà générés, {len(a_faire)} à générer")
    generateur, verrou, arret = Generateur(), threading.Lock(), threading.Event()

    def traiter(f: dict[str, Any]) -> None:
        if arret.is_set():
            return
        try:
            e = generateur.exemple(f)
        except errors.ClientError as erreur:
            # 403 (facturation, droits) : tous les appels suivants échoueraient, on arrête le lot
            if erreur.code == 403:
                arret.set()
            print(f"{f['scrutin']['uid']} échec : {str(erreur)[:120]}")
            return
        except Exception as erreur:  # un exemple en échec ne bloque pas le lot ; reprise possible
            print(f"{f['scrutin']['uid']} échec : {str(erreur)[:120]}")
            return
        with verrou, brut.open("a") as sortie:
            sortie.write(json.dumps(e, ensure_ascii=False) + "\n")
        print(f"{e['uid']} {e['type']:<22} {'gardé' if e['garde'] else 'rejeté'} {e['problemes']}")

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(traiter, a_faire))
    get_client().flush()
    if arret.is_set():
        raise SystemExit("Arrêt sur 403 : vérifier la facturation ou les droits du projet GCP")


def en_eval(uid: str) -> bool:
    return int(hashlib.sha1(uid.encode()).hexdigest(), 16) % PART_EVAL == 0


def separer(brut: Path, dossier: Path) -> dict[str, int]:
    gardes = [e for e in lire_jsonl(brut) if e["garde"]]
    tailles = {}
    for nom, lot in [
        ("train", [e for e in gardes if not en_eval(e["uid"])]),
        ("eval", [e for e in gardes if en_eval(e["uid"])]),
    ]:
        lignes = [exemple_chat(e["faits"], e["note"]) | {"uid": e["uid"]} for e in lot]
        (dossier / f"{nom}.jsonl").write_text(
            "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lignes)
        )
        tailles[nom] = len(lignes)
    return tailles


def estimer_jetons(faits: list[dict[str, Any]], echantillon: int = 10) -> int:
    client = client_gemini()
    total = sum(
        client.models.count_tokens(
            model=GEMINI_TEACHER_MODEL, contents=CONSIGNE_STYLE + message_redacteur(f)
        ).total_tokens
        or 0
        for f in faits[:echantillon]
    )
    return round(total / max(min(echantillon, len(faits)), 1))


def main() -> None:
    parser = argparse.ArgumentParser(description="Dataset du rédacteur (professeur + juge)")
    parser.add_argument("action", choices=["faits", "generer", "separer"])
    parser.add_argument("--dossier", type=Path, default=Path("data/redacteur"))
    parser.add_argument("--n", type=int, default=450)
    parser.add_argument("--limite", type=int, default=20, help="exemples à générer (payant)")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--graine", type=int, default=0)
    args = parser.parse_args()
    args.dossier.mkdir(parents=True, exist_ok=True)
    chemin_faits, brut = args.dossier / "faits.jsonl", args.dossier / "brut.jsonl"

    if args.action == "faits":
        o = Outils()
        faits = selectionner(
            o, candidats(Path("data/processed/surprises.parquet"), args.graine), args.n
        )
        chemin_faits.write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in faits))
        print(f"{len(faits)} scrutins -> {chemin_faits}")
        print(Counter(f["cas"][0]["type"] for f in faits).most_common())
        print(f"~{estimer_jetons(faits)} jetons d'entrée par note (count_tokens, gratuit)")
    elif args.action == "generer":
        generer(lire_jsonl(chemin_faits), brut, args.limite, args.workers)
    else:
        print(separer(brut, args.dossier))


if __name__ == "__main__":
    main()
