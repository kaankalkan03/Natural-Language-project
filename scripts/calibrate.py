"""Blind forms for people, and their agreement with the judge (rules: PROTOCOL.md).

    python scripts/calibrate.py forms     eval/form_bilingual.csv and eval/form_turkish.csv
    python scripts/calibrate.py kappa     reads eval/labels/*.csv, writes results/calibration.json
    python scripts/calibrate.py publish --kind bilingual   shows the mapping once all its labels are in

Label files are called bilingual_<name>.csv or turkish_<name>.csv and have the
columns item_id, answer (A, B, tie or review) and comment.
"""

import argparse
import csv
import json
import random
from collections import Counter

import blinding
from common import RESULTS, ROOT, SEED, read_jsonl, write_json
from judge import ANSWERS, load_items

FORM_ITEMS = 100
EVAL = ROOT / "eval"
KINDS = {"bilingual": ("kmr",), "turkish": ("tur", "eng")}
# A bilingual reader saw no reference, a Turkish reader did: compare like with like.
COMPARED_WITH = {"bilingual": "judge_src", "turkish": "c3"}


def form_items(order, identical, size=FORM_ITEMS):
    return [item for item in order if item not in identical][:size]


def form_rows(kind, items, rows, lines, mapping):
    for number, item in enumerate(items, 1):
        first, second = blinding.sides(mapping, item)
        yield {"no": number, "item_id": item} | {key: rows[item][key] for key in KINDS[kind]} | {
            "A": lines[item][first], "B": lines[item][second], "answer": "", "comment": ""}


def read_labels(path, kind):
    """Return {item_id: direct / pivot / tie / review}; empty answers are skipped."""
    mapping = blinding.load(f"{kind}_form")
    labels = {}
    with open(path, encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            answer = row["answer"].strip()
            if not answer:
                continue
            answer = {"a": "A", "b": "B"}.get(answer.lower(), answer.lower())
            if answer not in ("A", "B", "tie", "review"):
                raise SystemExit(f"{path.name}, {row['item_id']}: unknown answer {answer!r}")
            labels[row["item_id"]] = blinding.canonical(answer, blinding.sides(mapping, row["item_id"]))
    return labels


def kappa(pairs):
    """Cohen's kappa of [(x, y)]; None if it is not defined."""
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(x == y for x, y in pairs) / n
    left, right = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    expected = sum(left[k] * right[k] for k in left) / n ** 2
    return None if expected == 1 else (observed - expected) / (1 - expected)


def interval(pairs, resamples=2000):
    rng = random.Random(SEED)
    values = [kappa(rng.choices(pairs, k=len(pairs))) for _ in range(resamples)] if pairs else []
    values = sorted(v for v in values if v is not None)
    if len(values) < 0.9 * resamples:
        return None
    return [round(values[int(0.025 * len(values))], 3), round(values[int(0.975 * len(values)) - 1], 3)]


def agreement(pairs):
    """Agreement of [(person, judge)] over the four answers."""
    def decided(answer):
        return answer in ("direct", "pivot")

    both = [(x, y) for x, y in pairs if decided(x) and decided(y)]
    shown = [(x, y) for x, y in pairs if y != "review"]

    def rounded(value):
        return None if value is None else round(value, 3)

    return {
        "items": len(pairs),
        "kappa_decided": {"items": len(both), "kappa": rounded(kappa(both)), "interval": interval(both),
                          "agreement": rounded(sum(x == y for x, y in both) / len(both)) if both else None},
        "kappa_four_answers": {"kappa": rounded(kappa(pairs)), "interval": interval(pairs)},
        "judge_coverage": rounded(len(shown) / len(pairs)),
        "agreement_where_judge_answered": rounded(sum(x == y for x, y in shown) / len(shown)) if shown else None,
        "agreement_all": rounded(sum(x == y for x, y in pairs) / len(pairs)),
        "confusion_person_by_judge": {x: {y: sum(p == (x, y) for p in pairs) for y in ANSWERS} for x in ANSWERS},
    }


def command_forms():
    rows, lines, identical = load_items()
    items = form_items(blinding.judge_items(), identical)
    for kind in KINDS:
        table = list(form_rows(kind, items, rows, lines, blinding.load(f"{kind}_form")))
        EVAL.mkdir(exist_ok=True)
        with open(EVAL / f"form_{kind}.csv", "w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, table[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
        print(f"form_{kind}.csv: {len(table)} items")


def command_kappa():
    judge = {row["item_id"]: row for row in read_jsonl(RESULTS / "judge" / "judge_final.jsonl")}
    people = {path.stem: read_labels(path, path.stem.split("_")[0]) for path in sorted((EVAL / "labels").glob("*.csv"))}
    people = {name: labels for name, labels in people.items() if labels}
    result = {"judge": {}, "between_people": {}}
    for name, labels in people.items():
        kind = name.split("_")[0]
        result["judge"][name] = {"kind": kind, "compared_with": COMPARED_WITH[kind]} | agreement(
            [(answer, judge[item][COMPARED_WITH[kind]]) for item, answer in labels.items()])
    names = list(people)
    for n, one in enumerate(names):
        for two in names[n + 1:]:
            shared = sorted(people[one].keys() & people[two].keys())
            if shared:
                full = agreement([(people[one][i], people[two][i]) for i in shared])
                result["between_people"][f"{one} / {two}"] = {
                    key: full[key] for key in ("items", "kappa_decided", "kappa_four_answers", "agreement_all")}
    write_json(RESULTS / "calibration.json", result)
    print(json.dumps(result, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["forms", "kappa", "publish"])
    parser.add_argument("--kind", choices=list(KINDS), help="for publish: the form whose labels are complete")
    args = parser.parse_args()
    if args.command == "publish":
        blinding.publish(f"{args.kind}_form")
    else:
        {"forms": command_forms, "kappa": command_kappa}[args.command]()


if __name__ == "__main__":
    main()
