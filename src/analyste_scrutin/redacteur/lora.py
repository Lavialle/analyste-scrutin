import json
import shutil
import time
from pathlib import Path
from typing import Any

import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import DataCollatorForCompletionOnlyLM, SFTConfig, SFTTrainer

from analyste_scrutin.redacteur.consignes import messages_redacteur
from analyste_scrutin.redacteur.evaluation import faits_de
from analyste_scrutin.redacteur.serving.handler import EndpointHandler

HANDLER = Path(__file__).parent / "serving" / "handler.py"
# Couches fusionnées de Phi-3 : attention (qkv_proj, o_proj) et MLP (gate_up_proj, down_proj)
CIBLES = ["qkv_proj", "o_proj", "gate_up_proj", "down_proj"]
PARAMS_LORA: dict[str, Any] = {
    "r": 16,
    "alpha": 32,
    "dropout": 0.05,
    "epochs": 2,
    "lr": 2e-4,
    "batch": 1,
    "accumulation": 8,
    "longueur_max": 2048,
    "part_validation": 0.1,
}


def exiger_cuda() -> None:
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA invisible : le T4 serait facturé pour un calcul sur CPU")


def lire_jsonl(chemin: Path) -> list[dict[str, Any]]:
    return [json.loads(ligne) for ligne in chemin.read_text().splitlines() if ligne.strip()]


def finetuner(
    train: Path, sortie: Path, journaux: Path, modele_base: str, params: dict[str, Any]
) -> dict[str, float]:
    p = PARAMS_LORA | params
    cuda = torch.cuda.is_available()
    tokenizer = AutoTokenizer.from_pretrained(modele_base)
    modele = AutoModelForCausalLM.from_pretrained(
        modele_base,
        # Le T4 n'a pas de bf16 : poids en fp16, adaptateurs remontés en fp32 par peft
        torch_dtype=torch.float16 if cuda else torch.float32,
        device_map="cuda:0" if cuda else None,
    )
    modele.config.use_cache = False
    modele = get_peft_model(
        modele,
        LoraConfig(
            r=p["r"],
            lora_alpha=p["alpha"],
            lora_dropout=p["dropout"],
            target_modules=CIBLES,
            task_type="CAUSAL_LM",
        ),
    )
    entraines, total = modele.get_nb_trainable_parameters()

    # trl 0.12 attend une colonne « text » : gabarit appliqué ici, tel qu'à l'inférence
    exemples = Dataset.from_list(
        [
            {"text": tokenizer.apply_chat_template(e["messages"], tokenize=False)}
            for e in lire_jsonl(train)
        ]
    )
    decoupe = exemples.train_test_split(test_size=p["part_validation"], seed=0)
    # Perte sur la note seulement : le JSON des faits (≈ 700 jetons) n'est pas à apprendre
    collateur = DataCollatorForCompletionOnlyLM(
        response_template=tokenizer.encode("<|assistant|>", add_special_tokens=False),
        tokenizer=tokenizer,
    )
    config = SFTConfig(
        output_dir=str(journaux / "checkpoints"),
        num_train_epochs=p["epochs"],
        per_device_train_batch_size=p["batch"],
        per_device_eval_batch_size=p["batch"],
        gradient_accumulation_steps=p["accumulation"],
        learning_rate=p["lr"],
        lr_scheduler_type="cosine",
        warmup_ratio=0.05,
        fp16=cuda,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        max_seq_length=p["longueur_max"],
        packing=False,
        dataset_kwargs={"add_special_tokens": False},
        logging_steps=5,
        eval_strategy="epoch",
        save_strategy="no",
        report_to=["tensorboard"],
        logging_dir=str(journaux),
        seed=0,
    )
    debut = time.time()
    entraineur = SFTTrainer(
        model=modele,
        args=config,
        train_dataset=decoupe["train"],
        eval_dataset=decoupe["test"],
        processing_class=tokenizer,
        data_collator=collateur,
    )
    resultat = entraineur.train()
    evaluation = entraineur.evaluate()

    sortie.mkdir(parents=True, exist_ok=True)
    entraineur.save_model(str(sortie))
    # Le dossier de l'adaptateur est servi tel quel par l'image Hugging Face de Vertex
    shutil.copy(HANDLER, sortie / "handler.py")
    return {
        "perte_train": float(resultat.training_loss),
        "perte_validation": float(evaluation["eval_loss"]),
        "parametres_entraines": float(entraines),
        "part_parametres_entraines": entraines / total,
        "exemples_train": float(len(decoupe["train"])),
        "exemples_validation": float(len(decoupe["test"])),
        "minutes": (time.time() - debut) / 60,
    }


def generer_notes(
    eval_: Path, adaptateur: Path, modele_base: str, lot: int = 4
) -> list[dict[str, Any]]:
    # T4 (14,5 Go) : 7,6 Go de poids fp16 + ~0,4 Mo de cache KV par jeton ; 8 × 2000 jetons sature
    exemples = lire_jsonl(eval_)
    sorties: list[dict[str, Any]] = [{"uid": e["uid"]} for e in exemples]
    # Un modèle à la fois sur le GPU : la base (dossier vide), puis la base + LoRA fusionné
    for version, dossier in [("base", Path("/nonexistent")), ("lora", adaptateur)]:
        handler = EndpointHandler(str(dossier), modele_base)
        debut = time.time()
        for i in range(0, len(exemples), lot):
            messages = [messages_redacteur(faits_de(e), version) for e in exemples[i : i + lot]]
            for s, note in zip(sorties[i : i + lot], handler.generer(messages, {}), strict=True):
                s[version] = note
        for s in sorties:
            s[f"secondes_{version}"] = (time.time() - debut) / len(exemples)
        del handler
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    return sorties
