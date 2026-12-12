"""Clean NTREX-128 Kurmanji / Turkish / English, split it and freeze the test items.

    python scripts/prepare_data.py

Reads data/raw/ntrex/ (published files, byte for byte) and
data/cleaning_decisions.tsv (a person's decision for every flagged line).
Writes data/clean/ntrex.jsonl, data/cleaning_log.jsonl and data/frozen/.

Every rule looks at the source, the Turkish reference and the English
original only. No system output exists when this script is run.
"""

import csv
import json
import re
import unicodedata
from collections import Counter

from common import CLEAN, FROZEN, RAW, ROOT, SEED, read_jsonl, sha256_file, stable_order
from common import write_json, write_jsonl, write_text

FILES = {
    "kmr": "newstest2019-ref.kmr.txt",
    "tur": "newstest2019-ref.tur.txt",
    "eng": "newstest2019-src.eng.txt",
}
DEV_DOCUMENTS = 13
JUDGE_ITEMS = 300
DECISIONS = ROOT / "data" / "cleaning_decisions.tsv"


def read_lines(path):
    text = path.read_bytes().decode("utf-8")
    lines = text.replace("\r\n", "\n").split("\n")
    return lines[:-1] if lines[-1] == "" else lines


# --- Rules -----------------------------------------------------------------

def normalise(text):
    """Unicode, white space and quotation marks. Words are never changed."""
    text = unicodedata.normalize("NFC", text)
    text = "".join(" " if unicodedata.category(c) in ("Cc", "Zs") else c for c in text)
    text = re.sub(r"``|´´|‘‘|’’|''|[“”„]", '"', text)
    text = re.sub(r"[`´‘’]", "'", text)
    text = re.sub(r"(?<=\w) +(?=[,.;:?!](?:\s|$))", "", text)
    return re.sub(r" +", " ", text).strip()


def numbers(text):
    """The numbers of a sentence, without thousands separators."""
    text = re.sub(r"(?<=\d)[.,](?=\d{3}(?!\d))", "", text)
    return {str(int(n)) for n in re.findall(r"\d+", text)}


def flags(row):
    """Why a line needs a person's decision. An empty list means it is kept."""
    found = []
    kmr, tur, eng = (numbers(row[k]) for k in ("kmr", "tur", "eng"))
    if (tur & eng) - kmr:
        found.append("number_missing_in_kmr")
    if (kmr & eng) - tur:
        found.append("number_missing_in_tur")
    if not 0.5 <= len(row["kmr"]) / max(1, len(row["tur"])) <= 2:
        found.append("length_ratio")
    if re.search(r"(?<![^\W\d_])[^\W\d_]+\d+[^\W\d_]+", row["kmr"]) and not (
        re.search(r"[^\W\d_]+\d+[^\W\d_]+", row["eng"])
    ):
        found.append("digit_inside_word")
    if row["kmr"] == row["eng"]:
        found.append("source_is_not_kurmanji")
    return found


def load_raw():
    source = json.loads((RAW / "SOURCE.json").read_text(encoding="utf-8"))
    for name, expected in source["sha256"].items():
        if sha256_file(RAW / name) != expected:
            raise SystemExit(f"{name} is not the published file (SHA-256 differs)")
    columns = {key: read_lines(RAW / name) for key, name in FILES.items()}
    documents = read_lines(RAW / "DOCUMENT_IDS.tsv")
    if len({len(c) for c in columns.values()} | {len(documents)}) != 1:
        raise SystemExit("the raw files do not have the same number of lines")
    return [
        {"item_id": f"ntrex-{n:04d}", "doc_id": documents[n - 1].strip()}
        | {key: lines[n - 1] for key, lines in columns.items()}
        for n in range(1, len(documents) + 1)
    ]


def load_decisions(path=DECISIONS):
    with open(path, encoding="utf-8", newline="") as file:
        return {row["item_id"]: row for row in csv.DictReader(file, delimiter="\t")}


def clean(raw, decisions):
    """Return (clean rows, log). Stops if a flagged line has no decision."""
    rows, log, seen, missing = [], [], {}, []
    for original in raw:
        row = dict(original)
        for key in FILES:
            row[key] = normalise(original[key])
            if row[key] != original[key].strip():
                log.append({"item_id": row["item_id"], "field": key, "action": "normalise",
                            "before": original[key], "after": row[key]})
        found = flags(row)
        if row["kmr"] in seen:
            found.append("duplicate_source")
        seen.setdefault(row["kmr"], row["item_id"])
        decision = decisions.get(row["item_id"])
        if found and decision is None:
            missing.append((row["item_id"], found))
            continue
        row["flags"] = []
        if decision:
            entry = {"item_id": row["item_id"], "flags": found,
                     "action": decision["action"], "reason": decision["reason"]}
            if decision["action"] == "drop":
                log.append(entry | {key: row[key] for key in FILES})
                continue
            if decision["action"] == "repair":
                if row["kmr"].count(decision["old"]) != 1:
                    raise SystemExit(f"{row['item_id']}: repair text not found exactly once")
                entry |= {"field": "kmr", "before": decision["old"], "after": decision["new"]}
                row["kmr"] = row["kmr"].replace(decision["old"], decision["new"])
            elif decision["action"] == "keep_flagged":
                row["flags"] = found
            elif decision["action"] != "keep":
                raise SystemExit(f"{row['item_id']}: unknown action {decision['action']}")
            log.append(entry)
        rows.append(row)
    if missing:
        for item_id, found in missing:
            print(f"no decision for {item_id}: {', '.join(found)}")
        raise SystemExit(f"{len(missing)} flagged lines need a row in {DECISIONS.name}")
    return rows, log


def split(rows, seed=SEED):
    """Whole documents go to dev or test; the judge order is fixed here too."""
    documents = stable_order({row["doc_id"] for row in rows}, f"{seed}-split")
    dev_documents = set(documents[:DEV_DOCUMENTS])
    dev = [r["item_id"] for r in rows if r["doc_id"] in dev_documents]
    test = [r["item_id"] for r in rows if r["doc_id"] not in dev_documents]
    return dev, test, stable_order(test, f"{seed}-judge")


def main():
    rows, log = clean(load_raw(), load_decisions())
    dev, test, judge_order = split(rows)
    write_jsonl(CLEAN / "ntrex.jsonl", rows)
    write_jsonl(ROOT / "data" / "cleaning_log.jsonl", log)
    write_text(FROZEN / "dev.ids", "\n".join(dev) + "\n")
    write_text(FROZEN / "test.ids", "\n".join(test) + "\n")
    write_text(FROZEN / "judge_order.ids", "\n".join(judge_order) + "\n")
    documents = {row["item_id"]: row["doc_id"] for row in rows}
    frozen = [CLEAN / "ntrex.jsonl", *(FROZEN / f"{n}.ids" for n in ("dev", "test", "judge_order"))]
    manifest = {
        "seed": SEED,
        "lines_raw": len(load_raw()),
        "lines_clean": len(rows),
        "dev": {"items": len(dev), "documents": len({documents[i] for i in dev})},
        "test": {"items": len(test), "documents": len({documents[i] for i in test})},
        "judge_sample": f"first {JUDGE_ITEMS} items of judge_order.ids",
        "calibration": "first 100 judge items whose two translations differ",
        "log_actions": dict(sorted(Counter(entry["action"] for entry in log).items())),
        "kept_with_flag": sum(bool(row["flags"]) for row in rows),
        "sha256": {p.relative_to(ROOT).as_posix(): sha256_file(p) for p in frozen},
    }
    write_json(FROZEN / "manifest.json", manifest)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
