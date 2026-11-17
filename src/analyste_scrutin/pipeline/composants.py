from kfp.dsl import HTML, Dataset, Input, Metrics, Model, Output


def donnees_et_labels(legislatures: list, an: Output[Dataset], labels: Output[Dataset]) -> None:
    from pathlib import Path

    from analyste_scrutin.data import an_opendata
    from analyste_scrutin.data import labels as etiquetage

    Path(an.path).mkdir(parents=True, exist_ok=True)
    an_opendata.main([int(leg) for leg in legislatures], Path(an.path))
    etiquetage.main(Path(an.path), Path(labels.path))


def variables(
    an: Input[Dataset], labels: Input[Dataset], hemi_uri: str, variables: Output[Dataset]
) -> None:
    from pathlib import Path

    from analyste_scrutin.data import features

    features.main(Path(an.path), Path(hemi_uri), Path(labels.path), Path(variables.path))


def entrainer(
    variables: Input[Dataset],
    params_xgb: str,
    device: str,
    modele: Output[Model],
    metriques: Output[Metrics],
) -> bool:
    import json
    import tempfile
    from pathlib import Path

    from analyste_scrutin.model import train

    params = Path(tempfile.mkdtemp()) / "params.json"
    params.write_text(params_xgb)
    train.main(Path(variables.path), Path(modele.path), device, params)

    resultats = json.loads((Path(modele.path) / "metriques.json").read_text())
    for nom, valeur in resultats["test_propre"]["XGB"].items():
        metriques.log_metric(f"xgb_{nom}", valeur)
    metriques.log_metric("b1_pr_auc", resultats["test_propre"]["B1"]["pr_auc"])
    metriques.log_metric("b2_pr_auc", resultats["test_propre"]["B2"]["pr_auc"])
    b = resultats["barriere_1"]
    for nom in ("ecart", "ic95_bas", "ic95_haut"):
        metriques.log_metric(f"barriere_1_{nom}", b[nom])
    # Sortie unique (« Output ») : kfp.local ne résout pas une sortie nommée dans un dsl.If
    return bool(b["passe"])


def noter(
    variables: Input[Dataset],
    labels: Input[Dataset],
    params_xgb: str,
    device: str,
    surprises: Output[Dataset],
    suivi: Output[Metrics],
) -> None:
    import json
    import tempfile
    from pathlib import Path

    from analyste_scrutin.model import surprise

    tmp = Path(tempfile.mkdtemp())
    (tmp / "params.json").write_text(params_xgb)
    surprise.main(
        Path(variables.path),
        Path(labels.path),
        Path(surprises.path),
        tmp / "notation.json",
        device,
        tmp / "params.json",
    )
    for semestre, m in json.loads((tmp / "notation.json").read_text())["semestres"].items():
        suivi.log_metric(f"pr_auc_{semestre}", m["pr_auc"])


def derive(
    variables: Input[Dataset],
    surprises: Input[Dataset],
    rapport: Output[HTML],
    synthese: Output[Metrics],
) -> None:
    import json
    import shutil
    import tempfile
    from pathlib import Path

    from analyste_scrutin.monitoring import derive as monitoring

    tmp = Path(tempfile.mkdtemp())
    monitoring.main(Path(variables.path), Path(surprises.path), tmp, 90, 365)
    shutil.copy(tmp / "derive.html", rapport.path)
    resume = json.loads((tmp / "derive.json").read_text())
    synthese.log_metric("part_colonnes_en_derive", resume["part_colonnes_en_derive"])
    for score in ("p_dissidence", "surprise"):
        synthese.log_metric(f"derive_{score}", resume["colonnes"][score]["valeur"])
