import os

# Les tests ne doivent jamais envoyer de traces à Langfuse Cloud
os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
