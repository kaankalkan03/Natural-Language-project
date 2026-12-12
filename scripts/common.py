"""Paths, JSON Lines files and hashing shared by the scripts."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "ntrex"
CLEAN = ROOT / "data" / "clean"
FROZEN = ROOT / "data" / "frozen"
RESULTS = ROOT / "results"
SEED = 20261212


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stable_order(items, salt):
    """The items in a pseudo-random order that depends only on the salt.

    Sorting by a hash gives the same order on every Python version, which
    `random.shuffle` does not promise.
    """
    return sorted(items, key=lambda item: (sha256_text(f"{salt}|{item}"), item))


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path, value):
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def read_jsonl(path):
    with open(path, encoding="utf-8") as lines:
        return [json.loads(line) for line in lines if line.strip()]


def write_jsonl(path, rows):
    write_text(path, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


def read_ids(path):
    return Path(path).read_text(encoding="utf-8").split()
