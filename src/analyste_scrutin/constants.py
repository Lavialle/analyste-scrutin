import os

from dotenv import load_dotenv

load_dotenv()

GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "agentics-workflows-2")
GCP_REGION = os.getenv("GCP_REGION", "europe-west2")
GCP_BUCKET_NAME = os.getenv("GCP_BUCKET_NAME", "")
GCP_SERVICE_ACCOUNT = os.getenv("GCP_SERVICE_ACCOUNT", "")
GCP_ARTIFACT_REPO = os.getenv("GCP_ARTIFACT_REPO", "analyste-scrutin")
GCP_ACCELERATOR = os.getenv("GCP_ACCELERATOR", "NVIDIA_TESLA_T4")
GCP_ENDPOINT_ID = os.getenv("GCP_ENDPOINT_ID", "")

DATA_URI = os.getenv("DATA_URI", "data/raw")

# Seuls les Gemini 3.x sont ouverts au projet, et uniquement en région « global »
GEMINI_LOCATION = os.getenv("GEMINI_LOCATION", "global")
GEMINI_ORCHESTRATOR_MODEL = os.getenv("GEMINI_ORCHESTRATOR_MODEL", "gemini-3.5-flash")
GEMINI_TEACHER_MODEL = os.getenv("GEMINI_TEACHER_MODEL", "gemini-3.1-pro-preview")

BASE_MODEL = os.getenv("BASE_MODEL", "microsoft/Phi-3.5-mini-instruct")

PIPELINE_ROOT = f"gs://{GCP_BUCKET_NAME}/pipeline_root"
IMAGE_REGISTRY = f"{GCP_REGION}-docker.pkg.dev/{GCP_PROJECT_ID}/{GCP_ARTIFACT_REPO}"
