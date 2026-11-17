# Contribuer

## Mise en place

```bash
uv sync                  # groupes dev, pipeline, app (Python 3.12)
cp .env.example .env     # GCP_BUCKET_NAME, XGB_DEVICE=cuda si GPU local, clés Langfuse
make check               # ruff format --check, ruff, mypy, pytest
```

Le groupe `train` (torch, transformers, peft, trl) ne s'installe que pour le fine-tuning : `make install-train`.

`.env` n'est jamais commité. Toute nouvelle variable passe par `.env.example` et `src/analyste_scrutin/constants.py`.

## Chaîne de traitement

| Étape | Commande | Sortie |
|---|---|---|
| Open data AN (16e et 17e) | `make fetch-an` | `data/an/*.parquet` |
| Export Hemi | `make export-hemi` | `data/raw/*.parquet` |
| Labels | `make labels` | `data/processed/labels.parquet` |
| Variables pré-scrutin | `make variables` | `data/processed/variables.parquet` |
| Réglage Optuna | `make regler` | `artefacts/surprise/params.json` |
| Baselines, XGBoost, barrière 1 | `make entrainer` | `artefacts/surprise/` |
| Notation des surprises | `make noter` | `data/processed/surprises.parquet` |
| Rapport de dérive | `make derive` | `artefacts/monitoring/derive.html` |
| Tout, dans KFP | `make pipeline-local` | `artefacts/kfp_local/` |

`data/`, `artefacts/`, `dist/` et `pipeline.json` sont ignorés par git.

## Règles de modélisation

- **Aucune fuite temporelle.**
  - Une variable ne lit que ce qui précède strictement la date du scrutin : le jour même est exclu.
  - Les colonnes connues seulement après le vote (`INTERDITES` dans `data/features.py`) ne deviennent jamais des variables.
  - Les tests `test_features.py` le vérifient. Toute nouvelle variable y ajoute son cas.
- **Découpage temporel uniquement.**
  - Évaluation en walk-forward : pas de validation croisée aléatoire.
  - Optuna ne voit que les données d'avant `DEBUT_TEST_PROPRE`.
- **Probabilités calibrées.** La surprise vaut −log p(vote observé). Un changement de modèle ou de pondération garde une calibration strictement monotone, et se juge aussi sur le log loss, pas seulement sur la PR-AUC.
- **Label.**
  - Majorité recalculée du groupe parmi pour, contre et abstention.
  - Les exclusions sont signalées (`motif_exclusion`), pas supprimées.
  - Les mises au point ne modifient pas le label.
- **Référentiels.** `gouvernements.csv`, `soutiens.csv` et `blocs.csv` (dans `data/referentiel/`) se modifient avec leur source.

## Données Hemi

Accès en lecture seule (rôle `hemi_lecture`, par ssh). L'export ne se lance jamais pendant les créneaux de la pipeline Hemi (01h, 03h, 07h, 08h et 15h UTC) : le script refuse de tourner à ces heures-là.

## Cloud (GCP `agentics-workflows-2`, `europe-west2`)

- **Tout se valide d'abord en local** : tests, puis `make pipeline-local`.
- **Les actions qui créent une ressource payante exigent `CONFIRM=1`** : soumission du pipeline, entraînement GPU, endpoint.
- **L'endpoint n'a pas de scale-to-zero** : on le supprime après usage.
- **Les composants KFP installent le paquet depuis un wheel publié sur `gs://<bucket>/wheels/<commit>/`** (`make push-wheel`), faute d'Artifact Registry. Le wheel correspond à un commit : le code doit donc être commité avant la publication.

## Code

- **Langue** : noms et messages en français, comme le reste du code.
- **Style** :
  - annotations de type sur toutes les signatures (`mypy` en `disallow_untyped_defs`) ;
  - pandas et DuckDB vectorisés plutôt que des boucles ;
  - imports absolus uniquement.
- **Commentaires** : seulement pour un *pourquoi* non évident, en une ligne.
- **Composants KFP** (`pipeline/composants.py`) : chaque fonction est autonome, avec ses imports à l'intérieur, et délègue au `main` du module concerné.
- **Tests** : chaque comportement nouveau a son test dans `tests/`, sur données synthétiques. Aucun test ne lit `data/`.

## Commits

- **Format** : [Conventional Commits](https://www.conventionalcommits.org/fr/) (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`), avec le message en français.
- **Avant chaque commit** : `make check` passe.
- **Auteur** : le commit est signé par son auteur, sans trailer de co-auteur ajouté par un outil.
