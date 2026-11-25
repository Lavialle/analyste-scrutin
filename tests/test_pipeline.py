import json
from pathlib import Path

from analyste_scrutin.pipeline.pipeline import compiler_pipeline


def test_notation_conditionnee_a_la_barriere_1(tmp_path: Path) -> None:
    spec = json.loads(compiler_pipeline("local", tmp_path / "p.json").read_text())
    racine = spec["root"]["dag"]["tasks"]
    assert {"donnees-et-labels", "variables", "entrainer"} <= racine.keys()
    barriere = next(t for t in racine.values() if "triggerPolicy" in t)
    # La condition doit lire la sortie « Output » : seule forme que kfp.local sait résoudre
    assert "pipelinechannel--entrainer-Output" in barriere["triggerPolicy"]["condition"]
    sous_dag = spec["components"][barriere["componentRef"]["name"]]["dag"]["tasks"]
    assert set(sous_dag) == {"noter", "derive"}


def test_registre_conditionne_a_la_barriere_2_et_gpu_sur_vertex(tmp_path: Path) -> None:
    from analyste_scrutin.pipeline.redacteur import compiler_pipeline as compiler_redacteur

    spec = json.loads(compiler_redacteur("vertex", tmp_path / "r.json").read_text())
    racine = spec["root"]["dag"]["tasks"]
    assert {"dataset-redacteur", "finetuner", "generer-notes", "evaluer"} <= racine.keys()
    barriere = next(t for t in racine.values() if "triggerPolicy" in t)
    assert "pipelinechannel--evaluer-Output" in barriere["triggerPolicy"]["condition"]
    assert set(spec["components"][barriere["componentRef"]["name"]]["dag"]["tasks"]) == {
        "enregistrer"
    }
    executeurs = spec["deploymentSpec"]["executors"]
    gpu = {
        nom for nom, e in executeurs.items() if "accelerator" in e["container"].get("resources", {})
    }
    assert gpu == {"exec-finetuner", "exec-generer-notes"}
    for nom in gpu:
        env = {v["name"]: v["value"] for v in executeurs[nom]["container"].get("env", [])}
        assert env.get("LD_LIBRARY_PATH") == "/usr/local/nvidia/lib64"


def test_paquets_gpu_alignes_sur_le_groupe_train() -> None:
    import tomllib

    from packaging.requirements import Requirement

    from analyste_scrutin.pipeline.redacteur import PAQUETS_GPU
    from analyste_scrutin.pipeline.wheel import RACINE

    projet = tomllib.loads((RACINE / "pyproject.toml").read_text())
    groupe = {Requirement(r).name for r in projet["dependency-groups"]["train"]}
    epingles = {Requirement(p) for p in PAQUETS_GPU}
    assert {p.name for p in epingles} == groupe
    verrou = tomllib.loads((RACINE / "uv.lock").read_text())
    versions = {p["name"]: p["version"] for p in verrou["package"]}
    for p in epingles:
        assert p.specifier.contains(versions[p.name]), f"{p} ≠ uv.lock {versions[p.name]}"
