from functools import cache
from typing import Any

from google.cloud import aiplatform

from analyste_scrutin.constants import GCP_ENDPOINT_ID, GCP_PROJECT_ID, GCP_REGION
from analyste_scrutin.redacteur.consignes import messages_redacteur


@cache
def endpoint() -> tuple[aiplatform.Endpoint, str]:
    aiplatform.init(project=GCP_PROJECT_ID, location=GCP_REGION)
    ep = aiplatform.Endpoint(GCP_ENDPOINT_ID)
    deployes = [d.display_name for d in ep.list_models()]
    if not deployes:
        raise RuntimeError(f"aucun modèle déployé sur l'endpoint {GCP_ENDPOINT_ID}")
    return ep, "lora" if deployes[0].endswith("-lora") else "base"


def rediger_endpoint(faits: dict[str, Any]) -> tuple[str, str]:
    ep, version = endpoint()
    reponse = ep.predict(
        instances=[{"messages": messages_redacteur(faits, version)}],
        parameters={"max_new_tokens": 512},
    )
    return str(reponse.predictions[0]["note"]), version
