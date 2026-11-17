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
PARAMETRES = {"max_new_tokens": 512, "do_sample": False, "repetition_penalty": 1.05}


class EndpointHandler:
    def __init__(self, model_dir: str = "/opt/huggingface/model") -> None:
        dossier = Path(model_dir)
        source = str(dossier) if (dossier / "config.json").exists() else MODELE_BASE
        self.tokenizer = AutoTokenizer.from_pretrained(source)
        self.model = AutoModelForCausalLM.from_pretrained(
            source,
            torch_dtype=torch.float16,
            device_map="cuda:0" if torch.cuda.is_available() else None,
        )
        if (dossier / "adapter_config.json").exists():
            from peft import PeftModel

            self.model = PeftModel.from_pretrained(self.model, str(dossier)).merge_and_unload()
        self.model.eval()
        self.version = "lora" if (dossier / "adapter_config.json").exists() else "base"

    @torch.inference_mode()
    def generer(self, messages: list[dict[str, str]], parametres: dict[str, Any]) -> str:
        entree = self.tokenizer.apply_chat_template(
            messages, add_generation_prompt=True, return_tensors="pt", return_dict=True
        ).to(self.model.device)
        sortie = self.model.generate(
            **entree,
            eos_token_id=self.tokenizer.eos_token_id,
            pad_token_id=self.tokenizer.eos_token_id,
            **(PARAMETRES | parametres),
        )
        debut = entree["input_ids"].shape[1]
        return str(self.tokenizer.decode(sortie[0, debut:], skip_special_tokens=True))

    def __call__(self, data: dict[str, Any]) -> dict[str, list[Any]]:
        parametres = data.get("parameters") or {}
        predictions = [
            {"note": self.generer(i["messages"], parametres).strip(), "version": self.version}
            for i in data["instances"]
        ]
        return {"predictions": predictions}
