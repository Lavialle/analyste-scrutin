import argparse
import subprocess
from pathlib import Path

from google.cloud import aiplatform

from analyste_scrutin.constants import (
    BASE_MODEL,
    GCP_ACCELERATOR,
    GCP_BUCKET_NAME,
    GCP_PROJECT_ID,
    GCP_REGION,
    GCP_SERVICE_ACCOUNT,
)

# Image Hugging Face de Google : transformers 4.46, comme le groupe train (peft 0.13.2)
IMAGE_HF = (
    "us-docker.pkg.dev/deeplearning-platform-release/gcr.io/"
    "huggingface-pytorch-inference-cu121.2-3.transformers.4-46.ubuntu2204.py311"
)
NOM = "redacteur-phi35"
MACHINE = "n1-standard-8"
HANDLER = Path(__file__).parent / "serving" / "handler.py"


def modele_base() -> aiplatform.Model:
    uri = f"gs://{GCP_BUCKET_NAME}/redacteur/base/"
    subprocess.run(["gcloud", "storage", "cp", str(HANDLER), uri], check=True)
    existants = aiplatform.Model.list(filter=f'display_name="{NOM}"')
    return aiplatform.Model.upload(
        display_name=NOM,
        artifact_uri=uri,
        serving_container_image_uri=IMAGE_HF,
        serving_container_environment_variables={"BASE_MODEL": BASE_MODEL},
        parent_model=existants[0].resource_name if existants else None,
        is_default_version=False,
        labels={"redacteur": "base"},
    )


def modele_lora() -> aiplatform.Model:
    # Version par défaut du registre : celle enregistrée par le pipeline après la barrière 2
    existants = aiplatform.Model.list(filter=f'display_name="{NOM}"')
    modele = aiplatform.Model(existants[0].resource_name) if existants else None
    if modele is None or modele.labels.get("redacteur") != "lora":
        raise SystemExit("Aucun LoRA dans le registre : lancer make soumettre-redacteur")
    return modele


def deployer(version: str) -> str:
    if not GCP_BUCKET_NAME:
        raise SystemExit("GCP_BUCKET_NAME manquant dans .env")
    aiplatform.init(project=GCP_PROJECT_ID, location=GCP_REGION)
    modele = modele_lora() if version == "lora" else modele_base()
    endpoints = aiplatform.Endpoint.list(filter=f'display_name="{NOM}"')
    endpoint = endpoints[0] if endpoints else aiplatform.Endpoint.create(display_name=NOM)
    modele.deploy(
        endpoint=endpoint,
        deployed_model_display_name=f"{NOM}-{version}",
        machine_type=MACHINE,
        accelerator_type=GCP_ACCELERATOR,
        accelerator_count=1,
        min_replica_count=1,
        max_replica_count=1,
        traffic_percentage=100,
        service_account=GCP_SERVICE_ACCOUNT or None,
    )
    # Une seule version servie à la fois : on retire les précédentes de l'endpoint
    for deploye in endpoint.list_models():
        if deploye.display_name != f"{NOM}-{version}":
            endpoint.undeploy(deployed_model_id=deploye.id)
    return str(endpoint.name)


def supprimer() -> None:
    aiplatform.init(project=GCP_PROJECT_ID, location=GCP_REGION)
    for endpoint in aiplatform.Endpoint.list(filter=f'display_name="{NOM}"'):
        endpoint.undeploy_all()
        endpoint.delete()
        print(f"endpoint {endpoint.name} supprimé")


def etat() -> None:
    aiplatform.init(project=GCP_PROJECT_ID, location=GCP_REGION)
    endpoints = aiplatform.Endpoint.list(filter=f'display_name="{NOM}"')
    if not endpoints:
        print("aucun endpoint : rien n'est facturé")
    for endpoint in endpoints:
        modeles = [d.display_name for d in endpoint.list_models()]
        print(f"endpoint {endpoint.name} : {modeles or 'aucun modèle déployé'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Endpoint Vertex AI du rédacteur")
    parser.add_argument("action", choices=["deployer", "supprimer", "etat"])
    parser.add_argument("--version", choices=["base", "lora"], default="base")
    args = parser.parse_args()
    if args.action == "deployer":
        identifiant = deployer(args.version)
        print(f"\nEndpoint prêt. Ajouter dans .env : GCP_ENDPOINT_ID={identifiant}")
    elif args.action == "supprimer":
        supprimer()
    else:
        etat()
