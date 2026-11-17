.PHONY: install install-train format lint typecheck test check guard-cloud export-hemi fetch-an labels variables entrainer regler noter derive wheel-local push-wheel pipeline-local compiler soumettre analyser faits-redacteur dataset-redacteur app deployer-redacteur supprimer-endpoint etat-endpoint compiler-redacteur soumettre-redacteur
.DEFAULT_GOAL := check

# Open data AN, 16e et 17e législatures -> data/an/*.parquet (zips mis en cache dans data/an/zips)
fetch-an:
	uv run python -m analyste_scrutin.data.an_opendata --legislatures 16 17 --sortie data/an

# Lecture seule par ssh (rôle hemi_lecture, peer) ; hors créneaux de la pipeline Hemi
export-hemi:
	uv run python scripts/export_hemi.py data/raw

install:
	uv sync

# Groupe GPU (torch, transformers 4.46, peft 0.13.2, trl) : seulement pour l'image d'entraînement
install-train:
	uv sync --group train

format:
	uv run ruff format .
	uv run ruff check --fix .

lint:
	uv run ruff format --check .
	uv run ruff check .

typecheck:
	uv run mypy src

# Code 5 = aucun test collecté, toléré tant que la suite est vide
test:
	uv run pytest || [ $$? -eq 5 ]

check: lint typecheck test

# Toute cible qui crée une ressource GCP payante dépend de celle-ci
guard-cloud:
	@test "$(CONFIRM)" = "1" || { echo "Action GCP : relancer avec CONFIRM=1"; exit 1; }

labels:
	uv run python -m analyste_scrutin.data.labels --entree data/an --sortie data/processed/labels.parquet

variables:
	uv run python -m analyste_scrutin.data.features

# XGB_DEVICE=cuda pour le GPU local
entrainer:
	uv run python -m analyste_scrutin.model.train

regler:
	uv run python -m analyste_scrutin.model.tuning

noter:
	uv run python -m analyste_scrutin.model.surprise

derive:
	uv run python -m analyste_scrutin.monitoring.derive

# Wheel du paquet pour les composants KFP (pas d'Artifact Registry) : gs://<bucket>/wheels/<commit>/
wheel-local:
	uv run python -m analyste_scrutin.pipeline.wheel essai-local

push-wheel:
	uv run python -m analyste_scrutin.pipeline.wheel publier

# Étapes 1 à 4 avec la barrière 1, exécutées par kfp.local (XGB_DEVICE=cuda pour le GPU)
pipeline-local:
	uv run python -m analyste_scrutin.pipeline.pipeline local

compiler:
	uv run python -m analyste_scrutin.pipeline.pipeline compiler

# Vertex AI Pipelines, CPU : exige le code commité et le wheel du commit publié (make push-wheel)
soumettre: guard-cloud
	uv run python -m analyste_scrutin.pipeline.pipeline soumettre

# Un vrai passage de l'agent (Gemini Flash, payant) : make analyser CONFIRM=1 SCRUTIN=VTANR5L17V1491
analyser: guard-cloud
	uv run python -m analyste_scrutin.agent.agent $(SCRUTIN)

# Dataset du rédacteur : faits déterministes (gratuit), puis professeur + juge (payant, reprise possible)
faits-redacteur:
	uv run python -m analyste_scrutin.redacteur.dataset faits

dataset-redacteur: guard-cloud
	uv run python -m analyste_scrutin.redacteur.dataset generer --limite $(or $(N),20)
	uv run python -m analyste_scrutin.redacteur.dataset separer

# Interface locale : http://localhost:8501
app:
	uv run streamlit run src/analyste_scrutin/app/main.py --server.headless true --browser.gatherUsageStats false

# Endpoint du rédacteur (T4, facturé à l'heure, pas de scale-to-zero) : supprimer après usage
deployer-redacteur: guard-cloud
	uv run python -m analyste_scrutin.redacteur.deploiement deployer --version $(or $(VERSION),base)

supprimer-endpoint:
	uv run python -m analyste_scrutin.redacteur.deploiement supprimer

etat-endpoint:
	uv run python -m analyste_scrutin.redacteur.deploiement etat

# Étapes 5 à 8 (LoRA sur T4, barrière 2, Model Registry) : publie data/redacteur/{train,eval}.jsonl
compiler-redacteur:
	uv run python -m analyste_scrutin.pipeline.redacteur compiler

soumettre-redacteur: guard-cloud
	uv run python -m analyste_scrutin.pipeline.redacteur soumettre
