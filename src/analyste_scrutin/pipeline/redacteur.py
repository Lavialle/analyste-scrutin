import argparse
import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

from kfp import compiler, dsl

from analyste_scrutin.constants import (
    BASE_MODEL,
    GCP_ACCELERATOR,
    GCP_BUCKET_NAME,
    GCP_PROJECT_ID,
    GCP_REGION,
    GCP_SERVICE_ACCOUNT,
    PIPELINE_ROOT,
)
from analyste_scrutin.pipeline import composants_redacteur as c
from analyste_scrutin.pipeline.wheel import (
    IMAGE_CPU,
    NOM_WHEEL,
    RACINE,
    Cible,
    chemin_wheel,
    code_modifie,
    commit_courant,
)
from analyste_scrutin.redacteur.evaluation import SEUIL_GARDE

NOM = "analyste-scrutin-redacteur"
# Groupe « train » du pyproject : torch de PyPI embarque CUDA, le pilote vient de l'hôte Vertex
PAQUETS_GPU = [
    "torch==2.8.0",
    "transformers==4.46.3",
    "peft==0.13.2",
    "trl==0.12.2",
    "accelerate==1.15.0",
    "datasets==5.0.1",
    "tensorboard==2.21.0",
]
DATASET_GCS = f"gs://{GCP_BUCKET_NAME}/redacteur/dataset"
PILOTE_NVIDIA = "/usr/local/nvidia/lib64"


def construire(cible: Cible) -> Callable[..., Any]:
    wheel = [chemin_wheel(cible)] if cible == "vertex" else []

    def composant(func: Callable[..., Any], gpu: bool = False) -> Any:
        paquets = wheel + PAQUETS_GPU if gpu and cible == "vertex" else wheel
        return dsl.component(func, base_image=IMAGE_CPU, packages_to_install=paquets)

    dataset = composant(c.dataset_redacteur)
    finetuner = composant(c.finetuner, gpu=True)
    generer_notes = composant(c.generer_notes, gpu=True)
    evaluer = composant(c.evaluer)
    enregistrer = composant(c.enregistrer)

    @dsl.pipeline(name=NOM, description="Étapes 5 à 8 : dataset, LoRA, base contre LoRA, registre")
    def pipeline(
        dossier_dataset: str,
        modele_base: str = BASE_MODEL,
        params_lora: str = "{}",
        seuil: float = SEUIL_GARDE,
        registre: bool = True,
    ) -> None:
        d = dataset(dossier=dossier_dataset).set_display_name("5. dataset du rédacteur")
        f = finetuner(
            train=d.outputs["train"], modele_base=modele_base, params_lora=params_lora
        ).set_display_name("6. fine-tuning LoRA (GPU)")
        g = generer_notes(
            eval_=d.outputs["eval_"], adaptateur=f.outputs["adaptateur"], modele_base=modele_base
        ).set_display_name("7a. notes base et LoRA (GPU)")
        e = evaluer(
            eval_=d.outputs["eval_"], notes=g.outputs["notes"], seuil=seuil
        ).set_display_name("7b. juge : base contre LoRA")
        e.set_env_variable("LANGFUSE_TRACING_ENABLED", "false")
        with dsl.If(e.outputs["Output"] == True, name="barriere-2-lora-bat-la-base"):  # noqa: E712
            enregistrer(
                adaptateur=f.outputs["adaptateur"], modele_base=modele_base, registre=registre
            ).set_display_name("8. Model Registry (LoRA fusionné au chargement)")
        if cible == "vertex":
            # n1-standard-8 + T4 : la mémoire et les CPU demandés fixent la machine
            for tache in (f, g):
                tache.set_accelerator_type(GCP_ACCELERATOR).set_accelerator_limit(1)
                tache.set_cpu_limit("8").set_memory_limit("30G")
                # Vertex monte le pilote ici sans l'ajouter au chemin : l'image slim ne le voit pas
                tache.set_env_variable("LD_LIBRARY_PATH", PILOTE_NVIDIA)

    return pipeline


def compiler_pipeline(cible: Cible, chemin: Path) -> Path:
    compiler.Compiler().compile(construire(cible), str(chemin))
    return chemin


def publier_dataset(dossier: Path) -> str:
    subprocess.run(
        [
            "gcloud",
            "storage",
            "cp",
            str(dossier / "train.jsonl"),
            str(dossier / "eval.jsonl"),
            f"{DATASET_GCS}/",
        ],
        check=True,
    )
    return DATASET_GCS


def soumettre(dossier: Path, params: Path | None) -> str:
    from google.cloud import aiplatform, storage

    if not GCP_BUCKET_NAME:
        raise SystemExit("GCP_BUCKET_NAME manquant dans .env")
    if modifs := code_modifie():
        raise SystemExit("Code non commité, le wheel ne correspondrait pas :\n" + "\n".join(modifs))
    wheel = f"wheels/{commit_courant()}/{NOM_WHEEL}"
    if not storage.Client(project=GCP_PROJECT_ID).bucket(GCP_BUCKET_NAME).blob(wheel).exists():
        raise SystemExit(f"gs://{GCP_BUCKET_NAME}/{wheel} absent : lancer make push-wheel")
    publier_dataset(dossier)

    aiplatform.init(project=GCP_PROJECT_ID, location=GCP_REGION)
    job = aiplatform.PipelineJob(
        display_name=NOM,
        template_path=str(compiler_pipeline("vertex", RACINE / "pipeline_redacteur.json")),
        pipeline_root=PIPELINE_ROOT,
        parameter_values={
            "dossier_dataset": f"/gcs/{GCP_BUCKET_NAME}/redacteur/dataset",
            "params_lora": params.read_text() if params else "{}",
        },
        enable_caching=True,
    )
    job.submit(service_account=GCP_SERVICE_ACCOUNT or None)
    return str(job._dashboard_uri())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=f"Pipeline KFP {NOM}")
    parser.add_argument("action", choices=["compiler", "soumettre"])
    parser.add_argument("--dossier", type=Path, default=Path("data/redacteur"))
    parser.add_argument("--params", type=Path, help="JSON qui surcharge PARAMS_LORA")
    parser.add_argument("--sortie", type=Path, default=Path("pipeline_redacteur.json"))
    args = parser.parse_args()
    if args.action == "soumettre":
        print(soumettre(args.dossier, args.params))
    else:
        print(json.dumps({"compile": str(compiler_pipeline("vertex", args.sortie))}))
