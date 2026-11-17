import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import duckdb

CRENEAUX_PIPELINE_HEMI_UTC = {1, 3, 7, 8, 15}
# Compte d'exploitation : rôle hemi_lecture en authentification peer, ni mot de passe ni sudo
PSQL = "psql assemblee_nationale -X -q -v ON_ERROR_STOP=1"

# Booléens castés en texte : COPY CSV écrit t/f, que DuckDB ne reconnaît pas comme booléens
REQUETES: dict[str, str] = {
    "votes_nominatifs": """
        SELECT scrutin_uid, numero_scrutin, date_scrutin, groupe_ref, depute_id, mandat_ref,
               vote, par_delegation::text AS par_delegation, cause_non_vote
        FROM public."VOTES_NOMINATIFS"
    """,
    "scrutins": 'SELECT * FROM public."SCRUTINS"',
    "mises_au_point": """
        SELECT scrutin_uid, acteur_ref, mandat_ref, "position",
               dysfonctionnement::text AS dysfonctionnement, depuis
        FROM public.v_mises_au_point
    """,
    "groupes": 'SELECT * FROM public."GROUPES"',
    "groupes_lignees": 'SELECT * FROM public."GROUPES_LIGNEES"',
    "deputes": """
        SELECT id, nom, prenom, groupe, "groupeAbrev", "departementNom", "departementCode",
               circo, is_former::text AS is_former
        FROM public.v_deputes_all
    """,
    "themes": """
        SELECT uid, dossier_ref, legislature, date_depot, categorie, retire_le
        FROM public."DOCUMENT_RESUMES"
    """,
}


def exporter_csv(hote: str, sql: str, chemin: Path) -> None:
    script = (
        "SET default_transaction_read_only = on;\n"
        f"COPY ({sql}) TO STDOUT WITH (FORMAT csv, HEADER);\n"
    )
    with chemin.open("wb") as f:
        subprocess.run(["ssh", "-C", hote, PSQL], input=script.encode(), stdout=f, check=True)


def main(sortie: Path, hote: str) -> None:
    heure = datetime.now(UTC).hour
    if heure in CRENEAUX_PIPELINE_HEMI_UTC:
        sys.exit(f"{heure} h UTC : créneau de la pipeline Hemi, réessayer à l'heure suivante.")

    sortie.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    with tempfile.TemporaryDirectory() as tmp:
        for nom, sql in REQUETES.items():
            csv = Path(tmp) / f"{nom}.csv"
            parquet = sortie / f"{nom}.parquet"
            exporter_csv(hote, sql, csv)
            con.execute(
                f"COPY (SELECT * FROM read_csv('{csv}', header = true, sample_size = -1)) "
                f"TO '{parquet}' (FORMAT parquet, COMPRESSION zstd)"
            )
            n = con.execute(f"SELECT count(*) FROM '{parquet}'").fetchone()
            print(f"{nom:<18} {n[0] if n else 0:>10,} lignes -> {parquet}")


if __name__ == "__main__":
    main(
        Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw"),
        os.getenv("HEMI_SSH_HOST", "hemi-prod"),
    )
