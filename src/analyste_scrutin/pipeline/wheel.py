import argparse
import subprocess
from importlib.metadata import version
from pathlib import Path
from typing import Literal

from kfp import dsl

from analyste_scrutin.constants import GCP_BUCKET_NAME

RACINE = Path(__file__).resolve().parents[3]
NOM_WHEEL = f"analyste_scrutin-{version('analyste-scrutin')}-py3-none-any.whl"
IMAGE_CPU = "python:3.12-slim-bookworm"
Cible = Literal["local", "vertex"]


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=RACINE, capture_output=True, text=True, check=True
    ).stdout.strip()


def commit_courant() -> str:
    return git("rev-parse", "--short=12", "HEAD")


def code_modifie() -> list[str]:
    sortie = git(
        "status", "--porcelain", "--untracked-files=no", "--", "src", "pyproject.toml", "uv.lock"
    )
    return sortie.splitlines()


def construire() -> Path:
    subprocess.run(["uv", "build", "--wheel", "--quiet"], cwd=RACINE, check=True)
    return RACINE / "dist" / NOM_WHEEL


def chemin_wheel(cible: Cible) -> str:
    if cible == "local":
        return str(RACINE / "dist" / NOM_WHEEL)
    # Vertex monte le bucket en lecture sous /gcs/ : pip installe le wheel comme un fichier local
    return f"/gcs/{GCP_BUCKET_NAME}/wheels/{commit_courant()}/{NOM_WHEEL}"


def publier() -> str:
    if not GCP_BUCKET_NAME:
        raise SystemExit("GCP_BUCKET_NAME manquant dans .env")
    if modifs := code_modifie():
        raise SystemExit(
            "Code non commité, le wheel ne correspondrait à aucun commit :\n" + "\n".join(modifs)
        )
    wheel = construire()
    uri = f"gs://{GCP_BUCKET_NAME}/wheels/{commit_courant()}/{NOM_WHEEL}"
    subprocess.run(["gcloud", "storage", "cp", str(wheel), uri], check=True)
    return uri


def essai_local() -> None:
    from kfp import local

    construire()

    @dsl.component(base_image=IMAGE_CPU, packages_to_install=[chemin_wheel("local")])
    def verifier_installation() -> str:
        from importlib.metadata import version

        from analyste_scrutin.data.features import FEATURES, referentiel

        n_gouv = len(referentiel("gouvernements.csv"))
        v = version("analyste-scrutin")
        return f"analyste-scrutin {v}, {len(FEATURES)} variables, {n_gouv} gouvernements"

    local.init(
        runner=local.SubprocessRunner(use_venv=True),
        pipeline_root=str(RACINE / "artefacts" / "kfp_local"),
    )
    print(verifier_installation().output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Wheel du paquet pour les composants KFP")
    parser.add_argument("action", choices=["publier", "essai-local"])
    args = parser.parse_args()
    if args.action == "publier":
        print(publier())
    else:
        essai_local()
