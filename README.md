# analyste-scrutin

[![CI](https://github.com/Lavialle/analyste-scrutin/actions/workflows/ci.yml/badge.svg)](https://github.com/Lavialle/analyste-scrutin/actions/workflows/ci.yml)

Après chaque scrutin public de l'Assemblée nationale, repérer les votes **inattendus** et les **expliquer** dans une note courte et neutre.

1. **XGBoost** estime, avec ce qu'on sait _avant_ le vote, la probabilité qu'un député s'écarte de la position de son groupe : `p_dissidence`.
2. **Après le vote**, chaque vote reçoit un score de surprise : `−log p(vote observé)`.
3. **Un agent** (Gemini Flash, boucle d'appels d'outils écrite à la main) interroge les données : surprises, historique du député, cohésion du groupe, mises au point.
4. **Un petit LLM, le « rédacteur »** (Phi-3.5-mini réglé par LoRA, servi sur un endpoint Vertex AI), transforme les faits réunis en note d'analyste. Repli sur Gemini Flash si l'endpoint est absent.

Seules des données publiques sont utilisées (open data de l'Assemblée, Licence Ouverte). La prédiction n'est jamais publiée comme un pronostic : elle sert à expliquer un vote après coup.

Spécification complète : [docs/SPEC.md](docs/SPEC.md).

## Architecture

```mermaid
flowchart LR
  subgraph OFF["Hors ligne · Vertex AI Pipelines"]
    direction TB
    AN[("Open data<br/>Assemblée nationale")] --> P1["Pipeline 1 · CPU<br/>XGBoost + surprises<br/>barrière 1"]
    P1 --> PQ[("Parquet sur GCS<br/>scores, labels, votes")]
    P1 --> EV["Evidently<br/>rapport de dérive"]
    PQ --> DS["Dataset du rédacteur<br/>professeur + juge"]
    DS --> P2["Pipeline 2 · GPU T4<br/>LoRA + barrière 2"]
    P2 --> REG[("Model Registry")]
  end
  subgraph ON["En ligne · Streamlit"]
    direction TB
    UI["Streamlit · 4 pages"] --> AG["Boucle de l'agent"]
    AG --> T["Outils DuckDB"]
  end
  subgraph SV["Services managés"]
    direction TB
    GEM["Gemini Flash<br/>orchestrateur"]
    EP["Endpoint Vertex · T4<br/>Phi-3.5-mini"]
    LF["Langfuse<br/>traces · coût · pouce"]
  end
  T --> PQ
  EV --> UI
  REG --> EP
  AG <--> GEM
  AG -->|"rediger(faits)"| EP
  AG --> LF
```

| Brique | Choix |
| --- | --- |
| Pipelines | KFP v2 (`kfp.dsl`) sur Vertex AI Pipelines. Chaque composant installe le wheel du projet, versionné par commit. |
| Modèle de surprise | XGBoost `hist`, Optuna, calibration de Platt, validation _walk-forward_ |
| Rédacteur | Phi-3.5-mini-instruct, LoRA fp16 (PEFT + TRL), perte sur la note seulement |
| Service | Endpoint Vertex AI, image Hugging Face + `handler.py` |
| Agent | Gemini Flash sur Vertex, 7 outils sur Parquet via DuckDB |
| Suivi | Langfuse (agent, outils, coût, pouce de l'utilisateur), Evidently (dérive) |
| Interface | Streamlit : scrutins, note de l'agent, performances, dérive |

## Résultats

### Modèle de surprise (pipeline 1)

2,03 millions de votes nominatifs sur 14 020 scrutins (16e et 17e législatures), prévalence de la dissidence ≈ 3,2 %. Test propre : les plis 2026, jamais vus par Optuna.

| Modèle | PR-AUC | ROC-AUC | Rappel à 30 % de précision |
| --- | --- | --- | --- |
| B0 : prévalence constante | 0,032 | 0,48 | 0 |
| B1 : taux de dissidence passé du député | 0,105 | 0,76 | 0 |
| B2 : régression logistique | 0,256 | 0,79 | 0,26 |
| **XGBoost** | **0,260** | **0,81** | **0,29** |

La PR-AUC est la métrique principale : avec 3 % de positifs, la ROC-AUC flatte le modèle, et la PR-AUC d'un modèle au hasard vaut la prévalence.

**Barrière 1** : écart de PR-AUC entre XGBoost et B1, intervalle de confiance à 95 % par bootstrap **par scrutin entier** (les votes d'un même scrutin sont corrélés). Écart de 0,154, IC95 [0,140 ; 0,169] : la barrière passe.

À noter : XGBoost ne bat B2 que de peu, les variables portent l'essentiel de l'information. Entraîné sur la 16e législature et testé sur la 17e, il tombe à une PR-AUC de 0,13 (dissolution de 2024, recompositions de groupes), d'où le suivi de dérive.

### Rédacteur (pipeline 2)

**Dataset** : distillation de Gemini 3.1 Pro (le « professeur ») vers Phi-3.5-mini. Les faits sont extraits sans LLM (DuckDB), avec la civilité des députés ; le professeur écrit la note, un juge Gemini Flash rejette les faits absents et les contresens, des contrôles de forme vérifient la longueur et le vocabulaire. 147 notes gardées sur 150, séparées par hachage du scrutin (1 sur 4 en éval) : 117 en train, 30 en éval.

**Run du 27/11/2026** (`analyste-scrutin-redacteur-20261127125849`, T4, 50 min de pipeline) :

| Sur les 30 notes d'éval | Base | LoRA |
| --- | --- | --- |
| **Gardées** (fidèles et bien formées) | 1/30 (3 %) | **15/30 (50 %)** |
| Fidèles aux faits (juge) | 1/30 | 16/30 |
| Forme correcte | 22/30 | 28/30 |
| Mots en moyenne | 227 | 193 |

**L'apport du LoRA est net.** Sur les mêmes 30 entrées, le LoRA réussit 14 notes que la base rate, et la base aucune que le LoRA rate (McNemar exact, p ≈ 1e-4).

**Barrière 2** : le LoRA doit battre la base **et** garder au moins 60 % de ses notes. Il bat la base mais reste à 50 %, intervalle de confiance à 95 % (Wilson) [33 % ; 67 %] : il n'entre pas au Model Registry. Le plancher n'est ni atteint ni exclu.

Les rejets restants du LoRA : genre mal accordé (4 notes), chiffres du modèle mal attribués (dissidents attendus, indice d'accord), mise au point mal lue, un cas inventé, deux notes au-delà de 260 mots.

Les 4 erreurs de genre portent toutes sur des exemples dont les faits n'ont pas la civilité : les 100 premiers exemples ont été générés avant son ajout (37 exemples de train sur 117 et 11 d'éval sur 30 l'ont). Sur l'éval, le LoRA garde 9 notes sur 11 avec la civilité, 6 sur 19 sans (test exact de Fisher, p ≈ 0,02). À confirmer : les deux groupes viennent de lots de génération différents. La base, elle, invente des noms de groupes ou de numéros d'amendements.

Un premier run sur 6 exemples d'éval (25/11 : base 1/6, LoRA 3/6) ne permettait pas de conclure : une note y valait 17 points.

## Démarrage

```bash
cp .env.example .env   # puis remplir
uv sync                # groupes dev, pipeline, app
make check             # ruff, mypy, pytest
make app               # Streamlit sur http://localhost:8501
MODE_REDACTION=faits make app   # interrupteur : brouillons (défaut) · faits · off
```

Le groupe `train` (torch, transformers, peft, trl) ne sert qu'aux étapes GPU : `uv sync --group train`.

### Chaîne en local

```bash
make fetch-an     # open data AN (16e et 17e législatures) -> data/an
make labels       # dissidence par vote
make variables    # fenêtres glissantes strictement avant le scrutin
make entrainer    # XGBoost (XGB_DEVICE=cuda pour le GPU)
make noter        # surprises walk-forward
make derive       # rapport Evidently
```

### Sur Vertex AI

Toute cible qui crée une ressource GCP payante exige `CONFIRM=1`.

```bash
make push-wheel                                   # wheel du commit courant sur GCS
make soumettre CONFIRM=1                          # pipeline 1 : étapes 1 à 4, barrière 1
make dataset-redacteur CONFIRM=1 N=50             # notes du professeur filtrées par le juge
make soumettre-redacteur CONFIRM=1                # pipeline 2 : LoRA, barrière 2, registre
make deployer-redacteur CONFIRM=1 VERSION=base    # endpoint T4, facturé à l'heure
make supprimer-endpoint                           # à lancer après usage
make etat-endpoint                                # vérifie que rien n'est facturé
```

`soumettre` et `soumettre-redacteur` refusent du code non commité : le wheel publié doit correspondre au commit.

## Organisation

```text
src/analyste_scrutin/
├── data/          open data AN, labels, variables
├── model/         XGBoost, réglage Optuna, surprises
├── monitoring/    dérive Evidently
├── pipeline/      pipelines KFP, composants, wheel
├── redacteur/     faits, dataset professeur + juge, LoRA, évaluation, endpoint
├── agent/         boucle de l'agent et outils DuckDB
└── app/           Streamlit
```

La CI (GitHub Actions) lance ruff, mypy et pytest à chaque push sur `main` et sur chaque pull request, sans identifiants GCP ni groupe `train`.

## Incidents et décisions

| Date | Incident | Décision |
| --- | --- | --- |
| 17/11 | Toutes les API Vertex répondent `403 : There are issues with your billing account` (compte de facturation de l'école) | Dataset arrêté à 100 notes sur 430 prévues ; repli Gemini pour la rédaction |
| 24/11 | Premier run du LoRA : torch ne voit pas le T4 et entraîne sur CPU, facturé comme un GPU (0 pas en 50 min) | Vertex monte le pilote dans `/usr/local/nvidia/lib64` sans l'ajouter au chemin de l'image slim : `LD_LIBRARY_PATH` posé sur les tâches GPU, vérifié par un job de test sur T4 ; les composants GPU échouent désormais tout de suite sans CUDA |
| 25/11 | L'étape d'évaluation (CPU) plante sur `No module named 'torch'` | Elle importait un utilitaire depuis le module GPU ; import déplacé vers un module CPU |
| 27/11 | Avec 30 exemples d'éval, la génération base/LoRA sature le T4 (`CUDA out of memory`) | 7,6 Go de poids fp16 et ~0,4 Mo de cache KV par jeton : lots de 8 ramenés à 4 |
| — | Le cache KFP est invalidé à chaque commit, puisque le wheel change | Deux pipelines séparés : réessayer le LoRA ne relance pas 45 min de CPU |
| — | Quota GPU : pas de L4 | T4, donc LoRA en fp16 (le T4 n'a pas de bf16) |

## Limites

- Seuls les scrutins publics sont nominatifs : biais de sélection vers les votes importants ou disputés.
- L'éval du rédacteur compte 30 exemples : assez pour montrer l'apport du LoRA, pas pour situer son taux par rapport au plancher de 60 %.
- La fidélité est jugée par un LLM (Gemini Flash), sans relecture humaine.
- Streamlit tourne en local, pas sur Cloud Run.
- L'endpoint n'a pas de _scale-to-zero_ : il est déployé pour la démo puis supprimé.
