# Projet de cours : l'analyste de scrutin

_Rédigé le 16/11/2026, pour rouvrir une conversation avec Claude sans tout réexpliquer._

## 1. Le contexte

- **Le cours** impose quatre choses : fine-tuner un modèle via **Kubeflow**, le déployer sur un **endpoint GCP**, le **monitorer avec Langfuse**, et livrer une **interface Streamlit**. Le projet se fait **en une journée, à trois**.
- **Précisé par Ange le 16/11/2026** :
  - le pipeline s'écrit avec `kfp.dsl` (Kubeflow Pipelines) et tourne sur **Vertex AI Pipelines** ;
  - le fine-tuning vu en cours était un **LoRA sur un LLM**, avec un dataset pour faire parler un modèle comme Yoda ;
  - l'essentiel est de fine-tuner quelque chose, et d'utiliser et de comprendre le pipeline.
- **Le domaine** : les votes de l'Assemblée nationale. Il s'appuie sur Hemi (dépôt `hemi-infra`, dans ce dossier), une application qui rend lisibles les travaux de l'Assemblée. Angel est développeur back de Hemi.
- **Le projet est séparé de Hemi.** Il vit dans un autre dépôt. `hemi-infra` est sorti de Google le 29/10/2026 (TCK-101), et `tests/test_plus_de_cloud.py` y refuse toute trace de GCP. On n'utilise que des **données publiques** (Licence Ouverte de l'Assemblée), jamais le schéma `app` de Hemi (mesure d'usage, appareils).
- **La prédiction n'est pas publiée.** Elle sert à expliquer un vote après coup, jamais à pronostiquer publiquement le vote d'un élu.

## 2. Le sujet

**Après chaque scrutin, repérer les votes inattendus et les expliquer.**

1. **Un modèle de gradient boosting**, entraîné uniquement sur ce qu'on sait _avant_ le scrutin, estime la probabilité qu'un député s'écarte de la ligne de son groupe (`p_dissidence`).
2. **Après le scrutin**, chaque vote observé reçoit un **score de surprise** :
   - −log p(vote observé) ;
   - en pratique, une dissidence avec un `p_dissidence` faible, ou un alignement avec un `p_dissidence` élevé.
3. **Un agent LLM** prend les votes les plus surprenants d'un scrutin, va chercher leur contexte avec des outils, et rédige une note : dissidence isolée, fronde collective, erreur de vote annoncée par une mise au point, alliance inhabituelle.

On ne parle pas de « vrai vote » mais de **vote attendu** : le modèle dit ce qui était probable, pas ce qui aurait dû se passer.

## 3. La définition de la dissidence (le label)

- **Dissidence** : position du député ≠ position majoritaire de son groupe sur ce scrutin.
  - Cette position est publiée par l'Assemblée (`positionMajoritaire`, dans la répartition des votes par groupe de chaque scrutin).
  - À défaut, on la recalcule : c'est la position la plus fréquente parmi les votants du groupe.
- **On n'étiquette que les votants** (pour, contre, abstention).
- **On exclut ou on signale :**
  - les votes par délégation (`par_delegation`) ;
  - les groupes sans position majoritaire nette ;
  - les non-inscrits.
- **L'abstention face à un groupe qui vote pour ou contre compte comme dissidence.** C'est une convention, à écrire dans le rapport.
- **Le contrôle de cohérence** : en moyenne, un député vote avec son groupe dans environ 95 % des cas (référence : le taux de loyauté de Datan). Si ce n'est pas ce qu'on trouve, l'étiquetage a un problème.
- **Les mises au point** (`miseAuPoint`, table `MISES_AU_POINT` de Hemi) sont des votes que le député déclare après coup avoir voulu émettre autrement. C'est du bruit de label documenté par l'Assemblée. On les garde comme cas d'étude pour l'agent, et on ne change pas le label.

## 4. Les données

**L'option la plus rapide : un export de la base Hemi**, déjà nettoyée. Angel le lance sur le serveur, en lecture seule, hors des passages de la pipeline (01h, 03h, 07h, 08h, 15h UTC).

- `VOTES_NOMINATIFS` : environ 1,35 M de lignes, avec `scrutin_uid`, `date_scrutin`, `groupe_ref`, `depute_id`, `vote`, `par_delegation`, `cause_non_vote`. Le groupe y est corrigé quand l'Assemblée publie `PO0`.
- `SCRUTINS` : `titre`, `objet_libelle`, `demandeur`, `code_type_vote`, `sort_code`, `dossier_ref`, `date_scrutin`, `numero`, et les décomptes.
- `MISES_AU_POINT` (vue `v_mises_au_point`), les groupes (`GROUPES`), les députés (`v_deputes_all`), les thèmes des dossiers (`DOCUMENT_RESUMES.categorie`, via `dossier_ref`).
- **Ce que Hemi n'a pas** :
  - la `positionMajoritaire` officielle : on la recalcule, ou on la relit dans le JSON des scrutins ;
  - le texte et le groupe de l'auteur des amendements.

**Les autres sources :**

| Source                                                                                                | Utilisation                                                                 |
| ----------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| Open data de l'Assemblée (data.assemblee-nationale.fr, scrutins des 16e et 17e législatures, en JSON) | La source de vérité, et la `positionMajoritaire`                            |
| Tricoteuses (`@tricoteuses/assemblee`, données nettoyées, PostgreSQL « Canutes »)                     | Les amendements nettoyés : auteur, groupe, exposé. Un plus si on a le temps |
| NosParlementaires (CSV et JSON quotidiens, API) et CIVIX (data.gouv)                                  | Pour recouper notre nettoyage                                               |
| Datan (taux de loyauté et de proximité)                                                               | La définition de référence et la base de comparaison                        |
| HowTheyVote.eu (Parlement européen)                                                                   | Un deuxième parlement, pour une extension éventuelle                        |

**La limite à écrire dans le rapport** : seuls les scrutins publics sont nominatifs, et les votes à main levée n'y figurent pas. Il y a donc un biais de sélection vers les votes importants ou disputés.

## 5. Les variables : seulement ce qui est connu avant le scrutin

C'est le piège principal. La position du groupe se calcule à partir du vote lui-même : elle définit le label et **ne doit jamais servir de variable**.

| Variable                                                        | Calcul                                                                                                                                |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| Groupe du député ; groupe dans la majorité ou dans l'opposition | Tables des groupes                                                                                                                    |
| Groupe du demandeur du scrutin, ou de l'auteur de l'amendement  | `SCRUTINS.demandeur` ; nom de l'auteur extrait du titre (« l'amendement n° X de M./Mme Y ») puis relié à son groupe                   |
| Relation entre le groupe du député et celui de l'auteur         | Même groupe, groupe allié, groupe opposé : la variable qui compte le plus dans la littérature (Kornilova et al., 2018)                |
| Type de vote                                                    | Amendement, article, ensemble, motion : les motifs de `api/services/parcours.py` dans Hemi                                            |
| Thème du dossier                                                | `categorie` du résumé Hemi                                                                                                            |
| Taux de dissidence passé du député                              | Fenêtre glissante, **strictement avant** la date du scrutin                                                                           |
| Cohésion passée du groupe                                       | Indice d'accord de Hix, Noury et Roland, ou de Rice, en fenêtre glissante                                                             |
| Proximité passée entre le député et le groupe du demandeur      | Fenêtre glissante                                                                                                                     |
| Dissidence récente en hausse                                    | Pente sur les N derniers votes. C'est un signal avancé : en Italie, la baisse de cohérence d'un élu avec son parti annonce son départ |

Les **points idéaux** (NOMINATE ou IRT) sont la référence de la science politique. On les ajoute plus tard, si on a le temps.

## 6. Le modèle et l'évaluation

- **XGBoost**, plutôt que LightGBM : Vertex AI fournit un conteneur de prédiction tout fait pour XGBoost, ce qui évite d'écrire un conteneur.
  - Classes très déséquilibrées : `scale_pos_weight`.
  - Une sortie : `p_dissidence`.
- **Le découpage est temporel** (_walk-forward_, comme un backtest) : on entraîne sur le passé et on teste sur les scrutins suivants. On peut aussi entraîner sur la 16e législature et tester sur la 17e : c'est un vrai changement de régime.
- **La métrique principale** : la PR-AUC sur la classe dissidente, plus le rappel à une précision fixée. Jamais l'exactitude : « toujours aligné » atteint déjà environ 95 %.
- **Les références à battre** (« meilleur que la concurrence ») :
  - B0 : toujours aligné. La PR-AUC vaut alors la prévalence de la dissidence.
  - B1 : le taux de dissidence passé du député. C'est ce qu'offrent Datan et les sites du même genre.
  - B2 : une régression logistique sur les mêmes variables.
- **Aucun modèle public ne prédit la dissidence à l'Assemblée** : nous serions les premiers sur cette tâche. Battre B1 est probable, mais ce n'est pas garanti avant d'avoir mesuré.
- **Les références d'autres pays** sont citées pour situer le résultat, pas pour s'y comparer directement : Voting Prediction Framework (2025, 5 parlements, précision de 78 à 85 %), Parlement européen (random forest à 73-74 %), Congrès américain (Kraft et al., 2016, environ 90 %).

## 7. L'architecture et les technologies

**Deux modèles, deux rôles :**

- **XGBoost** produit les scores de surprise. Il est noté en _batch_ par le pipeline, sans endpoint : la surprise se calcule après le vote.
- **Un petit LLM ouvert réglé par LoRA, le « rédacteur »**, transforme la sortie des outils en note d'analyste. C'est **le modèle fine-tuné du cours**, déployé sur l'endpoint. L'exercice est le même que Yoda (un transfert de style) avec une utilité réelle : un format constant, neutre, sans rien ajouter aux faits, et moins cher qu'un grand modèle.

| Brique                           | Choix                                                                                                                                                                                                                                                                                                                                                                                              | Pourquoi                                                                                                                                                                                                                                                                                                    |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pipeline                         | **`kfp.dsl` (KFP v2), compilé et soumis à Vertex AI Pipelines**                                                                                                                                                                                                                                                                                                                                    | Le cadre du cours                                                                                                                                                                                                                                                                                           |
| Étapes du pipeline               | 1. données et labels → 2. variables → 3. XGBoost et évaluation, avec une barrière : on continue seulement si la PR-AUC bat B1 → 4. notation de tous les scrutins (surprises en Parquet) → 5. dataset du rédacteur → 6. **fine-tuning LoRA sur GPU** → 7. évaluation du modèle de base face au modèle LoRA, avec une deuxième barrière → 8. fusion de LoRA dans le modèle, Model Registry, endpoint | Deux barrières de qualité visibles dans la démo                                                                                                                                                                                                                                                             |
| Étape GPU dans KFP               | Composant `@dsl.component` (ou conteneur), avec `.set_accelerator_type("NVIDIA_L4").set_accelerator_limit(1)` et assez de mémoire                                                                                                                                                                                                                                                                  | Vertex attribue le GPU à cette seule étape                                                                                                                                                                                                                                                                  |
| Modèle de base du rédacteur      | **Celui du TP Yoda**, pour réutiliser son notebook. À défaut, un modèle _instruct_ de 1 à 3 milliards de paramètres qui parle bien français (par exemple la famille Qwen 2.5)                                                                                                                                                                                                                      | Un LoRA de 1,5 à 3 milliards de paramètres sur quelques centaines d'exemples prend environ 10 à 30 min sur un L4                                                                                                                                                                                            |
| Fine-tuning                      | Hugging Face **PEFT** (LoRA) et **TRL** (`SFTTrainer`), comme pour Yoda                                                                                                                                                                                                                                                                                                                            | Rien de nouveau à apprendre                                                                                                                                                                                                                                                                                 |
| Dataset du rédacteur             | 300 à 500 couples (sortie des outils en JSON → note), écrits par un modèle « professeur » (Gemini Pro sur Vertex), relus et filtrés par un LLM juge (pas de fait absent de l'entrée) ; 10 % gardés pour l'évaluation                                                                                                                                                                               | La même logique que le dataset Yoda : entrée, puis réponse dans le style voulu                                                                                                                                                                                                                              |
| Service du rédacteur             | **Endpoint Vertex AI** avec un conteneur de service de LLM (vLLM ou TGI, proposés par Vertex et Model Garden ; prendre l'URI dans la doc le jour même), sur une machine à GPU L4                                                                                                                                                                                                                   | Reprendre la méthode de déploiement du TP si le cours en a montré une                                                                                                                                                                                                                                       |
| Orchestrateur de l'agent         | **Gemini Flash sur Vertex AI**, boucle d'appels d'outils écrite à la main, sans framework. Il appelle les outils, puis transmet les faits réunis au rédacteur (endpoint)                                                                                                                                                                                                                           | Un modèle de 1 à 3 milliards de paramètres enchaîne mal les appels d'outils                                                                                                                                                                                                                                 |
| Outils de l'agent                | `surprises(scrutin)` (lit les scores en Parquet), `scrutin(uid)`, `historique_depute(id)`, `mises_au_point(scrutin)`, `votes_similaires(...)`, `cohesion_groupe(...)`, `rediger(faits)` (appelle l'endpoint)                                                                                                                                                                                       | Ils lisent des Parquet avec DuckDB                                                                                                                                                                                                                                                                          |
| Stockage                         | Parquet dans un bucket GCS, lu par DuckDB                                                                                                                                                                                                                                                                                                                                                          | Pas de base à monter                                                                                                                                                                                                                                                                                        |
| Monitoring de l'agent            | **Langfuse Cloud**, région UE, offre gratuite ; décorateur `@observe` du SDK Python sur l'agent, sur chaque outil et sur l'appel au rédacteur                                                                                                                                                                                                                                                      | Traces, appels d'outils, coût et latence du rédacteur. Scores : avis de l'utilisateur (pouce dans Streamlit) et LLM juge (« la note ne dit-elle que ce que montrent les outils ? »). Comparer le rédacteur LoRA au modèle de base sur les mêmes entrées, avec les _datasets_ et les expériences de Langfuse |
| Monitoring du modèle de surprise | Rapport **Evidently** (dérive des variables et des scores) produit par le pipeline et affiché dans Streamlit                                                                                                                                                                                                                                                                                       | La dérive est réelle : recompositions de groupes, dissolution de 2024, législature de 2027                                                                                                                                                                                                                  |
| Interface                        | **Streamlit** sur **Cloud Run**                                                                                                                                                                                                                                                                                                                                                                    | Quatre pages : un scrutin et ses votes surprenants ; la note de l'agent, avec un lien vers sa trace Langfuse et une bascule modèle de base / LoRA ; les performances (courbes PR face à B0, B1, B2) ; le monitoring                                                                                         |

**Le repli** : si l'endpoint du rédacteur n'est pas prêt, l'outil `rediger` appelle Gemini Flash avec une consigne de style, et le modèle LoRA est présenté par son évaluation hors ligne (étape 7).

## 8. Le plan de la journée (trois personnes, environ 9 h)

Le chemin critique est **la donnée et la plomberie GCP** (droits, quotas, déploiement d'endpoint de 15 à 30 min), pas le fine-tuning.

**À faire la veille (indispensable) :**

- **le quota de GPU**, à demander plusieurs jours avant : un projet GCP neuf a souvent un quota de 0 pour les L4 et les T4, aussi bien pour l'entraînement Vertex que pour le service. C'est le premier risque de la journée ;
- le notebook du TP Yoda, à faire tourner tel quel sur Vertex avec le modèle de base retenu ;
- un projet GCP avec la facturation, les API activées (Vertex AI, Cloud Run, Artifact Registry, Cloud Storage), un compte de service avec ses rôles, un bucket ;
- un compte Langfuse Cloud et ses clés ;
- un dépôt Git avec son squelette ;
- l'export Parquet de la base Hemi, lancé par Angel (votes, scrutins, groupes, mises au point, thèmes).

| Heure       | Personne A : données et modèle                                                                                                            | Personne B : Kubeflow et Vertex                                                                                                                                                                                                   | Personne C : agent, Langfuse, Streamlit                                                         |
| ----------- | ----------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| Heure       | Personne A : données et XGBoost                                                                                                           | Personne B : pipeline KFP et LoRA                                                                                                                                                                                                 | Personne C : agent, Langfuse, Streamlit                                                         |
| ---         | ---                                                                                                                                       | ---                                                                                                                                                                                                                               | ---                                                                                             |
| H0 à H0,5   | Lancement commun : schéma des Parquet, format d'entrée du rédacteur (JSON des faits), format de la note                                   |                                                                                                                                                                                                                                   |                                                                                                 |
| H0,5 à H2,5 | Labels, contrôle des 95 %, variables en fenêtres glissantes                                                                               | Pipeline `kfp.dsl` de bout en bout sur Vertex **avec des étapes factices**, plus une étape GPU qui fait tourner le LoRA du TP sur 20 exemples. Déployer tout de suite un endpoint du modèle de base : c'est l'étape la plus lente | Boucle de l'agent avec Gemini Flash et des outils simulés, traces Langfuse, squelette Streamlit |
| H2,5 à H4   | B0, B1, B2, XGBoost, découpage temporel, courbes PR, notation en _batch_                                                                  | Générer le dataset du rédacteur avec le professeur et le filtrer (à partir des premières surprises de A)                                                                                                                          | Vrais outils sur Parquet, page de la note, pouce envoyé à Langfuse                              |
| H4 à H5     | Rapport Evidently, page des performances                                                                                                  | **Lancer le vrai fine-tuning LoRA dans le pipeline**, puis l'évaluation base / LoRA et la fusion                                                                                                                                  | Outil `rediger` branché sur l'endpoint du modèle de base, en attendant le modèle LoRA           |
| H5 à H7     | Intégration : déploiement du modèle LoRA, bascule base / LoRA dans Streamlit, comparaison des deux dans Langfuse, Streamlit sur Cloud Run |                                                                                                                                                                                                                                   |                                                                                                 |
| H7 à H8     | Choix de 3 scrutins pour la démo, schéma du pipeline et de ses deux barrières pour l'oral                                                 |                                                                                                                                                                                                                                   |                                                                                                 |
| H8 à H9     | Répétition de la démo, captures, rapport                                                                                                  |                                                                                                                                                                                                                                   |                                                                                                 |

**Les risques et leurs parades :**

- **Quota de GPU à 0** : le demander plusieurs jours avant. En dernier recours, fine-tuner sur Colab avec le notebook du TP, et garder dans le pipeline l'enregistrement et le déploiement du modèle.
- **Droits IAM** : tout préparer la veille.
- **Endpoint de LLM lent à déployer** (souvent plus de 20 min) : déployer le modèle de base dès le matin et réutiliser le même endpoint.
- **Modèle LoRA pas prêt à temps** : le repli décrit au §7.
- **Fuite d'information dans les variables de XGBoost** : relecture croisée des fenêtres glissantes par une deuxième personne.

## 9. Ce qu'on peut affirmer, et ce qu'on ne peut pas

- **Faisable en une journée à trois** : oui, à trois conditions :
  - le quota de GPU obtenu à l'avance ;
  - le notebook du TP Yoda qui tourne déjà sur Vertex ;
  - un endpoint du modèle de base déployé dès le matin.

  Le LoRA lui-même est court (10 à 30 min de GPU). Ce qui coûte du temps : le dataset du rédacteur, l'étape GPU dans KFP et le déploiement de l'endpoint.

- **« Meilleur que la concurrence »** :
  - aucun outil public ne prédit la dissidence à l'Assemblée ;
  - nous pourrons affirmer « meilleur que la référence de loyauté (B1) » seulement si la mesure le montre ;
  - les chiffres des autres pays ne se comparent pas directement.
- **Ce qui rend le projet défendable** : des labels réels ; la classe rare traitée comme telle (PR-AUC) ; un découpage temporel sans fuite ; une dérive réelle à surveiller ; un agent qui explique au lieu de pronostiquer.

## 10. Les références

- Open data de l'Assemblée, votes : https://data.assemblee-nationale.fr/travaux-parlementaires/votes
- Datan, méthodologie : https://datan.fr/statistiques/aide
- Tricoteuses : https://app.unpkg.com/@tricoteuses/assemblee@3.2.0/files/README.md
- NosParlementaires : https://nosparlementaires.fr/donnees-ouvertes
- HowTheyVote.eu : https://github.com/HowTheyVote/data
- Kraft et al., 2016 : https://aclanthology.org/D16-1221.pdf
- Kornilova et al., 2018 : https://arxiv.org/pdf/1805.08182
- Voting Prediction Framework, 2025 : https://arxiv.org/html/2505.12535v1
- Prévision des votes au Parlement européen, 2025 : https://link.springer.com/article/10.1007/s13278-025-01452-9
- Changement de parti en Italie : https://doaj.org/article/ca60cf3f71914f008ea320cd3a68c074
- Political Actor Agent (agents LLM, AAAI 2025) : https://arxiv.org/abs/2412.07144v2
- Hix, Noury et Roland, cohésion : https://ideas.repec.org/a/cup/bjposi/v35y2005i02p209-234_00.html
- Biais de sélection des votes nominatifs : https://research-collection.ethz.ch/bitstream/20.500.11850/149877/1/eth-29566-01.pdf

## 11. Les questions

**Tranchées le 16/11/2026 :**

- Le pipeline s'écrit avec `kfp.dsl` sur Vertex AI Pipelines.
- Le fine-tuning est un LoRA sur un LLM, comme au TP Yoda.

**Encore ouvertes :**

1. Quel modèle de base le TP Yoda utilisait-il, et comment l'a-t-il déployé ? On reprend les deux.
2. Quel est le quota de GPU du projet GCP (L4 ou T4, pour l'entraînement et pour le service) ?
3. Quelle version de Gemini, pour l'orchestrateur et pour le professeur, et dans quelle région ?
4. Faut-il les amendements de Tricoteuses dès la première version, ou se contenter de l'auteur tiré du titre ?
