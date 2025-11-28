#!/usr/bin/env python3
# train/retrain_from_replay.py
"""
Merge original dataset + replay/replay_accepted.jsonl, dedupe, write merged_train.jsonl,
and call finetune_lora.py with merged file.

Usage:
python train/retrain_from_replay.py --min_new 20 --output_dir ../verilog_lora_round2
"""
import os, json, hashlib, random, subprocess, argparse
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--orig", type=str, default="../verilog_dataset.jsonl")
parser.add_argument("--replay", type=str, default="../replay/replay_accepted.jsonl")
parser.add_argument("--merged_out", type=str, default="merged_train.jsonl")
parser.add_argument("--min_new", type=int, default=1, help="minimum number of new examples required to retrain")
parser.add_argument("--output_dir", type=str, default="../verilog_lora_retrain")
parser.add_argument("--finetune_script", type=str, default="finetune_lora.py")
parser.add_argument("--num_epochs", type=int, default=1)
args = parser.parse_args()

ROOT = Path(__file__).resolve().parents[1]
orig_path = (ROOT / args.orig).resolve()
replay_path = (ROOT / args.replay).resolve()
merged_path = ROOT / args.merged_out

print("Paths:")
print(" orig:", orig_path)
print(" replay:", replay_path)
print(" merged_out:", merged_path)

items = []
seen = set()

def add_file(p):
    if not p.exists():
        print("File not found, skipping:", p)
        return 0
    added = 0
    with open(p, "r", errors="ignore") as f:
        for line in f:
            try:
                ex = json.loads(line)
                comp = ex.get("completion","")
                if not comp: continue
                h = hashlib.sha256(comp.encode("utf-8")).hexdigest()
                if h in seen: continue
                seen.add(h)
                items.append(ex)
                added += 1
            except Exception:
                continue
    return added

# add original first
print("Reading original dataset...")
add_file(orig_path)
before = len(items)
print("Base examples:", before)

# add replayed verified examples
print("Reading replay examples...")
new_added = add_file(replay_path)
print("New replay examples added:", new_added)

if new_added < args.min_new:
    print(f"Not enough new examples to retrain (have {new_added}, need {args.min_new}). Exiting.")
    exit(0)

# shuffle and write merged
random.shuffle(items)
with open(merged_path, "w") as fo:
    for ex in items:
        fo.write(json.dumps(ex)+"\n")
print("Wrote merged dataset with", len(items), "examples to", merged_path)

# call finetune script
import sys

# use the same Python interpreter that is running this script
python_exe = sys.executable
finetune_script_path = str(Path(__file__).parents[0] / args.finetune_script)

cmd = [
    python_exe,
    finetune_script_path,
    "--data_path", str(merged_path),
    "--val_path", str(ROOT / "verilog_dataset_val.jsonl"),
    "--output_dir", args.output_dir,
    "--num_train_epochs", str(args.num_epochs),
]
print("Running finetune command using interpreter:", python_exe)
print("Command:", " ".join(cmd))
subprocess.run(cmd, check=True)
