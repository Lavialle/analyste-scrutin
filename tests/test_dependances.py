import ast
import sys
from importlib.metadata import packages_distributions, requires
from pathlib import Path

import pytest
from packaging.requirements import Requirement

import analyste_scrutin

PAQUET = Path(analyste_scrutin.__file__).parent
# Modules exécutés par les composants KFP : ils ne voient que le wheel et ses dépendances
MODULES_COMPOSANTS = [
    "data",
    "model",
    "monitoring",
    "pipeline/composants.py",
    "pipeline/composants_redacteur.py",
    "redacteur/evaluation.py",
    "redacteur/dataset.py",
    "redacteur/deploiement.py",
    "constants.py",
]
# Modules des étapes GPU : le composant installe aussi le groupe « train »
MODULES_GPU = ["redacteur/lora.py", "redacteur/serving/handler.py"]
IMPORTS_TRAIN = {"torch", "transformers", "peft", "trl", "datasets", "accelerate"}
# Installé par KFP lui-même dans chaque conteneur, avant le wheel
FOURNIS_PAR_KFP = {"kfp"}


def imports_externes(fichier: Path) -> set[str]:
    noms = set()
    for noeud in ast.walk(ast.parse(fichier.read_text())):
        if isinstance(noeud, ast.Import):
            noms |= {a.name.split(".")[0] for a in noeud.names}
        elif isinstance(noeud, ast.ImportFrom) and noeud.module and noeud.level == 0:
            noms.add(noeud.module.split(".")[0])
    return noms - set(sys.stdlib_module_names) - {"analyste_scrutin"} - FOURNIS_PAR_KFP


@pytest.mark.parametrize("chemin", MODULES_COMPOSANTS)
def test_composants_n_importent_que_les_dependances_du_wheel(chemin: str) -> None:
    principales = {Requirement(r).name.lower() for r in requires("analyste-scrutin") or []}
    distributions = packages_distributions()
    racine = PAQUET / chemin
    fichiers = [racine] if racine.is_file() else list(racine.rglob("*.py"))
    for fichier in fichiers:
        for nom in imports_externes(fichier):
            fournisseurs = {d.lower() for d in distributions.get(nom, [])}
            assert fournisseurs & principales, (
                f"{fichier.name} importe {nom}, absent des dépendances"
            )


@pytest.mark.parametrize("chemin", MODULES_GPU)
def test_modules_gpu_n_importent_que_le_wheel_et_le_groupe_train(chemin: str) -> None:
    principales = {Requirement(r).name.lower() for r in requires("analyste-scrutin") or []}
    distributions = packages_distributions()
    for nom in imports_externes(PAQUET / chemin) - IMPORTS_TRAIN:
        assert {d.lower() for d in distributions.get(nom, [])} & principales, nom
