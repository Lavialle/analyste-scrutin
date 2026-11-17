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
