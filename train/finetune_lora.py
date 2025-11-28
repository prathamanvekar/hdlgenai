#!/usr/bin/env python3
# train/finetune_lora.py
"""
LoRA finetune script with CLI overrides for data path / val path.

Usage examples:
# basic quick run
python train/finetune_lora.py --data_path ../verilog_dataset.jsonl --val_path ../verilog_dataset_val.jsonl --output_dir ../verilog_lora_test --num_train_epochs 1

# retrain from merged data
python train/finetune_lora.py --data_path merged_train.jsonl --output_dir ../verilog_lora_round2 --num_train_epochs 1
"""
import os
import argparse
import json
from pathlib import Path
import hashlib
import random
import sys

import torch
from datasets import load_dataset
from transformers import AutoTokenizer, AutoModelForCausalLM, Trainer, DataCollatorForLanguageModeling
from transformers import TrainingArguments
from peft import LoraConfig, get_peft_model, TaskType

# -------------------------
# CLI
# -------------------------
parser = argparse.ArgumentParser()
parser.add_argument("--model_name", type=str, default="Salesforce/codegen-350M-mono", help="Base model name or local path")
parser.add_argument("--data_path", type=str, default=None, help="Path to train JSONL (each line: {prompt,completion})")
parser.add_argument("--val_path", type=str, default=None, help="Path to validation JSONL")
parser.add_argument("--output_dir", type=str, default="./verilog_lora", help="Where to save LoRA adapter")
parser.add_argument("--per_device_train_batch_size", type=int, default=1)
parser.add_argument("--gradient_accumulation_steps", type=int, default=8)
parser.add_argument("--num_train_epochs", type=int, default=1)
parser.add_argument("--learning_rate", type=float, default=2e-4)
parser.add_argument("--max_length", type=int, default=1024)
parser.add_argument("--lora_r", type=int, default=8)
parser.add_argument("--lora_alpha", type=int, default=32)
parser.add_argument("--lora_dropout", type=float, default=0.05)
parser.add_argument("--seed", type=int, default=42)
parser.add_argument("--fp16", action="store_true", help="Use fp16 (only on GPU)")
parser.add_argument("--logging_steps", type=int, default=10)
parser.add_argument("--save_total_limit", type=int, default=3)
args = parser.parse_args()

# -------------------------
# Paths & basic checks
# -------------------------
ROOT = Path(__file__).resolve().parents[1]
# default data paths if not provided
if args.data_path is None:
    args.data_path = str(ROOT / "verilog_dataset.jsonl")
if args.val_path is None:
    args.val_path = str(ROOT / "verilog_dataset_val.jsonl")

print("CONFIG:")
print(json.dumps(vars(args), indent=2))

# ensure data files exist
if not os.path.exists(args.data_path):
    raise FileNotFoundError(f"Train data not found: {args.data_path}")
if not os.path.exists(args.val_path):
    print("Warning: val_path not found — continuing without validation:", args.val_path)
    have_val = False
else:
    have_val = True

# set seed
torch.manual_seed(args.seed)
random.seed(args.seed)

# -------------------------
# Load tokenizer & model
# -------------------------
print("Loading tokenizer and base model:", args.model_name)
tokenizer = AutoTokenizer.from_pretrained(args.model_name, use_fast=True)

# ensure pad token available
if tokenizer.pad_token is None:
    # safest: reuse eos as pad to avoid resizing embeddings
    tokenizer.pad_token = tokenizer.eos_token
    print("Set tokenizer.pad_token to eos_token:", tokenizer.pad_token)

device = "cuda" if torch.cuda.is_available() else "cpu"

# load base model (dtype selection: float16 only if fp16 asked and CUDA available)
torch_dtype = torch.float16 if (args.fp16 and torch.cuda.is_available()) else torch.float32
print("Loading base model (this may download weights)... dtype:", torch_dtype)
model = AutoModelForCausalLM.from_pretrained(args.model_name, torch_dtype=torch_dtype, low_cpu_mem_usage=True)
model.to(device)

# -------------------------
# Inspect model to pick LoRA targets
# -------------------------
print("Inspecting model module names to choose LoRA target_modules...")
linear_names = set()
for name, module in model.named_modules():
    if isinstance(module, torch.nn.Linear):
        linear_names.add(name)

linear_sample = sorted(list(linear_names))[:200]
print("Example linear module names (first 50):", linear_sample[:50])

# heuristics for CodeGen / GPT-style architectures
if any("qkv_proj" in nm for nm in linear_names) or any("attn.qkv_proj" in nm for nm in linear_names):
    target_modules = ["qkv_proj", "out_proj"]
elif any("c_attn" in nm for nm in linear_names) or any("c_proj" in nm for nm in linear_names):
    target_modules = ["c_attn", "c_proj"]
else:
    # fallback - try common names (PEFT will substring-match)
    target_modules = ["q_proj", "k_proj", "v_proj", "o_proj", "c_attn", "c_proj"]

print("Using LoRA target_modules:", target_modules)

# -------------------------
# Configure LoRA + wrap model
# -------------------------
peft_config = LoraConfig(
    r=args.lora_r,
    lora_alpha=args.lora_alpha,
    target_modules=target_modules,
    lora_dropout=args.lora_dropout,
    bias="none",
    task_type=TaskType.CAUSAL_LM,
)
print("Wrapping model with LoRA (this will modify model in-place)...")
model = get_peft_model(model, peft_config)
try:
    model.print_trainable_parameters()
except Exception:
    # older/newer peft versions may not have print_trainable_parameters
    trainable = sum(p.numel() for n, p in model.named_parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f"trainable params: {trainable} || all params: {total} || trainable%: {trainable/total:.4f}")

# -------------------------
# Load dataset(s)
# -------------------------
print("Loading dataset(s)...")
data_files = {"train": args.data_path}
if have_val:
    data_files["validation"] = args.val_path

raw = load_dataset("json", data_files=data_files)
raw_train = raw["train"]
raw_val = raw["validation"] if have_val and "validation" in raw else None

# tokenization
def tokenize_fn(examples):
    # join prompt+completion for causal LM training
    texts = [p + c for p, c in zip(examples["prompt"], examples["completion"])]
    out = tokenizer(texts, truncation=True, max_length=args.max_length, padding=False)
    out["labels"] = out["input_ids"].copy()
    return out

print("Tokenizing train set...")
train_ds = raw_train.map(tokenize_fn, batched=True, remove_columns=raw_train.column_names)
val_ds = raw_val.map(tokenize_fn, batched=True, remove_columns=raw_val.column_names) if raw_val is not None else None

# -------------------------
# Training args + Trainer (safer, more compatible)
# -------------------------
print("Preparing TrainingArguments (compatibility mode)...")

# preferred kwargs (newer transformers)
preferred_ta = dict(
    output_dir=args.output_dir,
    per_device_train_batch_size=args.per_device_train_batch_size,
    gradient_accumulation_steps=args.gradient_accumulation_steps,
    num_train_epochs=args.num_train_epochs,
    learning_rate=args.learning_rate,
    save_total_limit=args.save_total_limit,
    logging_steps=args.logging_steps,
    save_strategy="epoch",
    evaluation_strategy="epoch" if val_ds is not None else "no",
    report_to="none",
)

# minimal kwargs (older transformers)
minimal_ta = dict(
    output_dir=args.output_dir,
    per_device_train_batch_size=args.per_device_train_batch_size,
    gradient_accumulation_steps=args.gradient_accumulation_steps,
    num_train_epochs=args.num_train_epochs,
    learning_rate=args.learning_rate,
    logging_steps=args.logging_steps,
)

# try preferred first, otherwise fallback
try:
    training_args = TrainingArguments(**preferred_ta)
    print("Using preferred TrainingArguments (newer transformers).")
except TypeError as e:
    print("Preferred TrainingArguments failed (likely older transformers).")
    print("TypeError:", e)
    print("Falling back to minimal TrainingArguments.")
    try:
        training_args = TrainingArguments(**minimal_ta)
        print("Using minimal TrainingArguments (fallback).")
    except Exception as e2:
        print("Failed to construct minimal TrainingArguments too. Re-raising.")
        raise

# -------------------------
# Data collator + Trainer
# -------------------------
data_collator = DataCollatorForLanguageModeling(tokenizer, mlm=False)

trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=train_ds,
    eval_dataset=val_ds if val_ds is not None else None,
    data_collator=data_collator,
    tokenizer=tokenizer,
)

# -------------------------
# Train
# -------------------------
print("Starting training...")
trainer.train()

# -------------------------
# Save LoRA adapter only (small)
# -------------------------
print("Saving LoRA adapter to:", args.output_dir)
os.makedirs(args.output_dir, exist_ok=True)
# model is a PeftModel so .save_pretrained will store adapters
try:
    model.save_pretrained(args.output_dir)
    print("Saved adapter to", args.output_dir)
except Exception as e:
    print("Failed to save adapter via model.save_pretrained():", e)
    # fallback: try to save state_dict
    try:
        torch.save(model.state_dict(), os.path.join(args.output_dir, "adapter_state.pt"))
        print("Saved adapter state_dict to adapter_state.pt")
    except Exception as e2:
        print("Also failed to save state_dict:", e2)

print("Done.")
