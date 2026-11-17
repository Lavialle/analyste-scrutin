# analyste-scrutin

Après chaque scrutin public de l'Assemblée nationale, repérer les votes inattendus et les expliquer. Spécification complète : [docs/SPEC.md](docs/SPEC.md).

- **XGBoost** : `p_dissidence` par député et par scrutin, surprise = −log p(vote observé), notation en batch.
- **Rédacteur** : petit LLM (Phi-3.5-mini) fine-tuné en LoRA, servi par un endpoint Vertex AI.
- **Agent** : Gemini Flash + outils DuckDB sur Parquet, tracé dans Langfuse.
- **Pipeline** : KFP v2 sur Vertex AI Pipelines, avec deux barrières de qualité.
- **Interface** : Streamlit (en local).

## Démarrage

```bash
cp .env.example .env   # puis remplir
uv sync                # groupes dev, pipeline, app
make check             # ruff, mypy, pytest
```

## Règle cloud

Tout se valide d'abord en local. Les cibles qui créent une ressource GCP payante (build/push d'image, soumission du pipeline, endpoint) exigent `CONFIRM=1`. L'endpoint n'a pas de scale-to-zero : le supprimer après usage.
