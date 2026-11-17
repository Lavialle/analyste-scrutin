"""Handler de l'image Hugging Face de Vertex AI : autonome, sans dépendance au paquet du projet.

Vertex copie le dossier d'artefacts GCS dans model_dir. S'il contient des poids complets
(config.json), ils sont servis ; s'il contient un adaptateur LoRA (adapter_config.json), il est
fusionné dans le modèle de base ; sinon le modèle de base du Hub est servi tel quel.
"""

import os
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODELE_BASE = os.environ.get("BASE_MODEL", "microsoft/Phi-3.5-mini-instruct")
# Fin de génération : celle de generation_config (<|end|>, <|assistant|>, <|endoftext|>)
PARAMETRES = {"max_new_tokens": 512, "do_sample": False, "repetition_penalty": 1.05}


class EndpointHandler:
    def __init__(
        self, model_dir: str = "/opt/huggingface/model", modele_base: str = MODELE_BASE
    ) -> None:
        dossier = Path(model_dir)
        source = str(dossier) if (dossier / "config.json").exists() else modele_base
        self.tokenizer = AutoTokenizer.from_pretrained(source, padding_side="left")
        cuda = torch.cuda.is_available()
        self.model = AutoModelForCausalLM.from_pretrained(
            source,
            torch_dtype=torch.float16 if cuda else torch.float32,
            device_map="cuda:0" if cuda else None,
        )
        self.version = "base"
        if (dossier / "adapter_config.json").exists():
            from peft import PeftModel

            self.model = PeftModel.from_pretrained(self.model, str(dossier)).merge_and_unload()
            self.version = "lora"
        self.model.eval()

    @torch.inference_mode()
    def generer(self, lot: list[list[dict[str, str]]], parametres: dict[str, Any]) -> list[str]:
        textes = [
            self.tokenizer.apply_chat_template(m, add_generation_prompt=True, tokenize=False)
            for m in lot
        ]
        # Le gabarit contient déjà les jetons spéciaux : pas de second <s>
        entree = self.tokenizer(
            textes, return_tensors="pt", padding=True, add_special_tokens=False
        ).to(self.model.device)
        sortie = self.model.generate(
            **entree, pad_token_id=self.tokenizer.pad_token_id, **(PARAMETRES | parametres)
        )
        debut = entree["input_ids"].shape[1]
        return [
            str(t).strip()
            for t in self.tokenizer.batch_decode(sortie[:, debut:], skip_special_tokens=True)
        ]

    def __call__(self, data: dict[str, Any]) -> dict[str, list[Any]]:
        notes = self.generer(
            [i["messages"] for i in data["instances"]], data.get("parameters") or {}
        )
        return {"predictions": [{"note": n, "version": self.version} for n in notes]}
