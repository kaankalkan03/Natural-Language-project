"""Translate a frozen set directly and through English with one NLLB checkpoint.

    python scripts/translate.py --check-length                       (development items)
    python scripts/translate.py --set ntrex_test                     (kmr -> tur)
    python scripts/translate.py --set ntrex_test --reverse           (tur -> kmr)
    python scripts/translate.py --set flores_devtest                 (after fetch_flores.py)

Writes results/predictions/<set>_<direction>.jsonl and a run record in
results/runs/. Both routes use the same model, beam size and length limit.
"""

import argparse
import datetime
import json
import platform
import subprocess
import time

from common import CLEAN, FROZEN, RESULTS, ROOT, SEED, read_ids, read_jsonl, sha256_file
from common import write_json, write_jsonl

MODEL = "facebook/nllb-200-distilled-600M"
REVISION = "f8d333a098d19b4fd9a8b18f94170487ad3f821d"
CODES = {"kmr": "kmr_Latn", "tur": "tur_Latn", "eng": "eng_Latn"}
BEAMS = 4
SHORT, LONG = 96, 256
LENGTH_FILE = RESULTS / "output_length.json"


def load_set(name):
    if name == "flores_devtest":
        return read_jsonl(ROOT / "private" / "flores_devtest.jsonl")
    rows = {row["item_id"]: row for row in read_jsonl(CLEAN / "ntrex.jsonl")}
    return [rows[item] for item in read_ids(FROZEN / f"{name.removeprefix('ntrex_')}.ids")]


def was_cut(sequence, eos):
    """True if generation stopped at the limit instead of at an end token.

    Position 0 holds the decoder start token, which is also the end token in
    NLLB, and position 1 holds the language code.
    """
    return eos not in sequence[2:]


class Nllb:
    """One checkpoint for every call."""

    def __init__(self, max_new_tokens, batch_size):
        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, set_seed

        set_seed(SEED)
        self.torch = torch
        self.max_new_tokens, self.batch_size = max_new_tokens, batch_size
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(MODEL, revision=REVISION, dtype=torch.float32)
        self.model.to(self.device).eval()

    def code_id(self, code):
        number = self.tokenizer.convert_tokens_to_ids(code)
        if number == self.tokenizer.unk_token_id:
            raise ValueError(f"{code} is not a language code of this tokenizer")
        return number

    def __call__(self, texts, source, target):
        """Translate and return a list of (text, was_cut) in the given order."""
        source_id, target_id = self.code_id(source), self.code_id(target)
        self.tokenizer.src_lang = source
        order = sorted(range(len(texts)), key=lambda n: -len(texts[n]))
        output = [None] * len(texts)
        for start in range(0, len(order), self.batch_size):
            batch = order[start:start + self.batch_size]
            inputs = self.tokenizer([texts[n] for n in batch], return_tensors="pt", padding=True)
            if not (inputs["input_ids"] == source_id).any(dim=1).all():
                raise RuntimeError(f"the source code {source} is missing from the input")
            with self.torch.inference_mode():
                sequences = self.model.generate(
                    **inputs.to(self.device), forced_bos_token_id=target_id, num_beams=BEAMS,
                    do_sample=False, max_new_tokens=self.max_new_tokens,
                ).tolist()
            if any(sequence[1] != target_id for sequence in sequences):
                raise RuntimeError(f"an output does not start with {target}")
            decoded = self.tokenizer.batch_decode(sequences, skip_special_tokens=True)
            for n, sequence, text in zip(batch, sequences, decoded):
                output[n] = (text.strip(), was_cut(sequence, self.tokenizer.eos_token_id))
            print(f"  {source} -> {target}: {min(start + self.batch_size, len(order))}/{len(order)}", flush=True)
        return output


def translate_set(rows, source, target, model):
    """Both routes for every row. `model(texts, source, target)` does one call."""
    texts = [row[source] for row in rows]
    direct = model(texts, CODES[source], CODES[target])
    first = model(texts, CODES[source], CODES["eng"])
    second = model([text for text, _ in first], CODES["eng"], CODES[target])
    return [
        {"item_id": row["item_id"], "direct": d, "pivot_en": en, "pivot": p,
         "cut": {"direct": d_cut, "pivot_step1": en_cut, "pivot_step2": p_cut}}
        for row, (d, d_cut), (en, en_cut), (p, p_cut) in zip(rows, direct, first, second)
    ]


def cut_shares(rows):
    return {call: sum(row["cut"][call] for row in rows) / len(rows)
            for call in ("direct", "pivot_step1", "pivot_step2")}


def choose_length(shares):
    return LONG if max(shares.values()) > 0.01 else SHORT


def run_record(name, direction, rows, model, seconds):
    import tokenizers
    import torch
    import transformers

    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return {
        "set": name, "direction": direction, "items": len(rows),
        "date": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "seconds": round(seconds), "repository_commit": commit,
        "frozen_manifest_sha256": sha256_file(FROZEN / "manifest.json"),
        "model": MODEL, "revision": REVISION, "dtype": "float32", "seed": SEED,
        "decoding": {"num_beams": BEAMS, "do_sample": False, "max_new_tokens": model.max_new_tokens,
                     "batch_size": model.batch_size},
        "cut_share": cut_shares(rows),
        "versions": {"python": platform.python_version(), "torch": torch.__version__,
                     "transformers": transformers.__version__, "tokenizers": tokenizers.__version__},
        "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", choices=["ntrex_dev", "ntrex_test", "flores_devtest"])
    parser.add_argument("--reverse", action="store_true", help="tur -> kmr")
    parser.add_argument("--check-length", action="store_true", help="choose max_new_tokens on the dev items")
    parser.add_argument("--batch-size", type=int, default=16)
    args = parser.parse_args()
    if args.check_length == bool(args.set):
        parser.error("give either --check-length or --set")

    if args.check_length:
        name, length = "ntrex_dev", SHORT
    else:
        if not LENGTH_FILE.exists():
            parser.error("run --check-length first")
        name, length = args.set, json.loads(LENGTH_FILE.read_text(encoding="utf-8"))["max_new_tokens"]
    source, target = ("tur", "kmr") if args.reverse else ("kmr", "tur")
    model = Nllb(length, args.batch_size)
    started = time.time()
    rows = translate_set(load_set(name), source, target, model)
    label = f"{name}{'_length_check' if args.check_length else ''}_{source}-{target}"
    write_jsonl(RESULTS / "predictions" / f"{label}.jsonl", rows)
    record = run_record(name, f"{source}-{target}", rows, model, time.time() - started)
    write_json(RESULTS / "runs" / f"{label}.json", record)
    print(json.dumps(record, indent=2))
    if args.check_length:
        chosen = choose_length(record["cut_share"])
        write_json(LENGTH_FILE, {"checked_with": SHORT, "cut_share": record["cut_share"], "max_new_tokens": chosen})
        print(f"max_new_tokens for all runs: {chosen}")


if __name__ == "__main__":
    main()
