import os
from pathlib import Path

import pytest

# Les tests ne doivent jamais envoyer de traces à Langfuse Cloud
os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
# Ni endpoint facturé : variable définie avant le chargement de .env, qui ne l'écrase pas
os.environ["GCP_ENDPOINT_ID"] = ""


@pytest.fixture
def outils(tmp_path: Path):  # type: ignore[no-untyped-def]
    from synthetique import creer

    from analyste_scrutin.agent.outils import Outils

    return Outils(creer(tmp_path))
