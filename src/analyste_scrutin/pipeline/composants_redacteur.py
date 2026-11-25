from kfp.dsl import Artifact, Dataset, Input, Metrics, Model, Output


def dataset_redacteur(
    dossier: str, train: Output[Dataset], eval_: Output[Dataset], metriques: Output[Metrics]
) -> None:
    import json
    import shutil
    from collections import Counter
    from pathlib import Path

    from analyste_scrutin.redacteur.evaluation import faits_de

    shutil.copy(Path(dossier) / "train.jsonl", train.path)
    shutil.copy(Path(dossier) / "eval.jsonl", eval_.path)
    for nom, artefact in [("train", train), ("eval", eval_)]:
        lignes = [json.loads(x) for x in Path(artefact.path).read_text().splitlines() if x]
        metriques.log_metric(f"exemples_{nom}", len(lignes))
        if nom == "train":
            types = Counter(faits_de(e)["cas"][0]["type"] for e in lignes)
            for type_, n in types.items():
                metriques.log_metric(f"train_{type_}", n)


def finetuner(
    train: Input[Dataset],
    modele_base: str,
    params_lora: str,
    adaptateur: Output[Model],
    journaux: Output[Artifact],
    metriques: Output[Metrics],
) -> None:
    import json
    from pathlib import Path

    from analyste_scrutin.redacteur import lora

    lora.exiger_cuda()
    params = json.loads(params_lora or "{}")
    resultats = lora.finetuner(
        Path(train.path), Path(adaptateur.path), Path(journaux.path), modele_base, params
    )
    for cle, valeur in (lora.PARAMS_LORA | params).items():
        metriques.log_metric(f"param_{cle}", valeur)
    for cle, valeur in resultats.items():
        metriques.log_metric(cle, valeur)
    adaptateur.metadata["modele_base"] = modele_base


def generer_notes(
    eval_: Input[Dataset], adaptateur: Input[Model], modele_base: str, notes: Output[Dataset]
) -> None:
    import json
    from pathlib import Path

    from analyste_scrutin.redacteur import lora

    lora.exiger_cuda()
    sorties = lora.generer_notes(Path(eval_.path), Path(adaptateur.path), modele_base)
    Path(notes.path).write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sorties))


def evaluer(
    eval_: Input[Dataset],
    notes: Input[Dataset],
    seuil: float,
    resultats: Output[Dataset],
    metriques: Output[Metrics],
) -> bool:
    import json
    from pathlib import Path

    from analyste_scrutin.redacteur.dataset import Generateur
    from analyste_scrutin.redacteur.evaluation import barriere_2, noter, synthese
    from analyste_scrutin.redacteur.lora import lire_jsonl

    lignes = noter(lire_jsonl(Path(eval_.path)), lire_jsonl(Path(notes.path)), Generateur().juger)
    Path(resultats.path).write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lignes)
    )
    synth = synthese(lignes)
    for cle, valeur in synth.items():
        metriques.log_metric(cle, valeur)
    passe = barriere_2(synth, seuil)
    metriques.log_metric("barriere_2", float(passe))
    # Sortie unique (« Output ») : kfp.local ne résout pas une sortie nommée dans un dsl.If
    return passe


def enregistrer(adaptateur: Input[Model], modele_base: str, registre: bool) -> str:
    if not registre:
        return "non enregistré (exécution locale)"

    from google.cloud import aiplatform

    from analyste_scrutin.constants import GCP_PROJECT_ID, GCP_REGION
    from analyste_scrutin.redacteur.deploiement import IMAGE_HF, NOM

    aiplatform.init(project=GCP_PROJECT_ID, location=GCP_REGION)
    existants = aiplatform.Model.list(filter=f'display_name="{NOM}"')
    # Nouvelle version par défaut du même modèle ; la fusion de LoRA a lieu au chargement
    modele = aiplatform.Model.upload(
        display_name=NOM,
        artifact_uri=adaptateur.uri,
        serving_container_image_uri=IMAGE_HF,
        serving_container_environment_variables={"BASE_MODEL": modele_base},
        parent_model=existants[0].resource_name if existants else None,
        is_default_version=True,
        labels={"redacteur": "lora"},
    )
    return str(modele.versioned_resource_name)
