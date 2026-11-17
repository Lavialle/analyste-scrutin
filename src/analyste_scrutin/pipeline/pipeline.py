import argparse
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from kfp import compiler, dsl

from analyste_scrutin.constants import (
    GCP_BUCKET_NAME,
    GCP_PROJECT_ID,
    GCP_REGION,
    GCP_SERVICE_ACCOUNT,
    PIPELINE_ROOT,
)
from analyste_scrutin.pipeline import composants
from analyste_scrutin.pipeline.wheel import (
    IMAGE_CPU,
    NOM_WHEEL,
    RACINE,
    Cible,
    chemin_wheel,
    code_modifie,
    commit_courant,
)

NOM = "analyste-scrutin-surprise"
SORTIE_LOCALE = RACINE / "artefacts" / "kfp_local"


def construire(cible: Cible) -> Callable[..., Any]:
    # En local, les composants tournent dans le .venv du projet (paquet déjà installé) ;
    # sur Vertex, chacun installe le wheel du commit depuis le bucket monté sous /gcs/
    paquets = [chemin_wheel(cible)] if cible == "vertex" else []

    def composant(func: Callable[..., Any]) -> Any:
        return dsl.component(func, base_image=IMAGE_CPU, packages_to_install=paquets)

    donnees_et_labels = composant(composants.donnees_et_labels)
    variables = composant(composants.variables)
    entrainer = composant(composants.entrainer)
    noter = composant(composants.noter)
    derive = composant(composants.derive)

    @dsl.pipeline(name=NOM, description="Étapes 1 à 4 : labels, variables, XGBoost, surprises")
    def pipeline(
        hemi_uri: str,
        params_xgb: str,
        device: str = "cpu",
        legislatures: list = [16, 17],  # noqa: B006  (KFP lit le défaut, jamais muté)
    ) -> None:
        d = donnees_et_labels(legislatures=legislatures).set_display_name("1. données et labels")
        v = variables(
            an=d.outputs["an"], labels=d.outputs["labels"], hemi_uri=hemi_uri
        ).set_display_name("2. variables")
        e = entrainer(
            variables=v.outputs["variables"], params_xgb=params_xgb, device=device
        ).set_display_name("3. XGBoost et évaluation")
        with dsl.If(e.outputs["Output"] == True, name="barriere-1-pr-auc-xgb-bat-b1"):  # noqa: E712
            n = noter(
                variables=v.outputs["variables"],
                labels=d.outputs["labels"],
                params_xgb=params_xgb,
                device=device,
            ).set_display_name("4. notation des surprises")
            derive(
                variables=v.outputs["variables"], surprises=n.outputs["surprises"]
            ).set_display_name("4b. dérive Evidently")
        v.set_memory_limit("16G").set_cpu_limit("4")
        # XGBoost sur CPU (hist) : 6 entraînements pour l'évaluation, 8 pour la notation
        for tache in (e, n):
            tache.set_memory_limit("32G").set_cpu_limit("8")

    return pipeline


def compiler_pipeline(cible: Cible, chemin: Path) -> Path:
    compiler.Compiler().compile(construire(cible), str(chemin))
    return chemin


def lancer_local(hemi: Path, params: Path, device: str) -> None:
    from kfp import local

    local.init(runner=local.SubprocessRunner(use_venv=False), pipeline_root=str(SORTIE_LOCALE))
    construire("local")(hemi_uri=str(hemi.resolve()), params_xgb=params.read_text(), device=device)


def soumettre(params: Path) -> str:
    from google.cloud import aiplatform, storage

    if not GCP_BUCKET_NAME:
        raise SystemExit("GCP_BUCKET_NAME manquant dans .env")
    if modifs := code_modifie():
        raise SystemExit("Code non commité, le wheel ne correspondrait pas :\n" + "\n".join(modifs))
    wheel = f"wheels/{commit_courant()}/{NOM_WHEEL}"
    if not storage.Client(project=GCP_PROJECT_ID).bucket(GCP_BUCKET_NAME).blob(wheel).exists():
        raise SystemExit(f"gs://{GCP_BUCKET_NAME}/{wheel} absent : lancer make push-wheel")

    aiplatform.init(project=GCP_PROJECT_ID, location=GCP_REGION)
    job = aiplatform.PipelineJob(
        display_name=NOM,
        template_path=str(compiler_pipeline("vertex", RACINE / "pipeline.json")),
        pipeline_root=PIPELINE_ROOT,
        parameter_values={
            "hemi_uri": f"/gcs/{GCP_BUCKET_NAME}/hemi",
            "params_xgb": params.read_text(),
            "device": "cpu",
        },
        enable_caching=True,
    )
    job.submit(service_account=GCP_SERVICE_ACCOUNT or None)
    return str(job._dashboard_uri())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=f"Pipeline KFP {NOM}")
    parser.add_argument("action", choices=["local", "compiler", "soumettre"])
    parser.add_argument("--hemi", type=Path, default=Path("data/raw"))
    parser.add_argument("--params", type=Path, default=Path("artefacts/surprise/params.json"))
    parser.add_argument("--device", default=os.getenv("XGB_DEVICE", "cpu"))
    parser.add_argument("--sortie", type=Path, default=Path("pipeline.json"))
    args = parser.parse_args()
    if args.action == "local":
        lancer_local(args.hemi, args.params, args.device)
    elif args.action == "soumettre":
        print(soumettre(args.params))
    else:
        print(json.dumps({"compile": str(compiler_pipeline("vertex", args.sortie))}))
