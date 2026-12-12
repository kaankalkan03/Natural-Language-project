"""BLEU and chrF++ for both routes, with paired bootstrap intervals over documents.

    python scripts/score.py --set ntrex_test
    python scripts/score.py --set ntrex_test --reverse
    python scripts/score.py --set flores_devtest

Reads results/predictions/<set>_<direction>.jsonl and writes
results/metrics/<set>_<direction>.json.
"""

import argparse
import json
import random
from collections import defaultdict

import sacrebleu
from sacrebleu.metrics import BLEU, CHRF

from common import RESULTS, SEED, read_jsonl, write_json
from prepare_data import normalise
from translate import load_set

ROUTES = ("direct", "pivot")
RESAMPLES = 1000


def metrics():
    # chrF++ is chrF with word bigrams (word_order=2).
    return {"bleu": BLEU(tokenize="13a"), "chrf++": CHRF(word_order=2)}


def statistics(metric, outputs, references):
    """Per-sentence counts whose sum gives the corpus score (as in sacreBLEU)."""
    return metric._extract_corpus_statistics(outputs, [references])


def corpus_score(metric, rows):
    return metric._aggregate_and_compute(rows).score


def percentile_interval(values, level=0.95):
    values = sorted(values)
    cut = (1 - level) / 2
    return [round(values[int(cut * (len(values) - 1) + 0.5)], 2),
            round(values[int((1 - cut) * (len(values) - 1) + 0.5)], 2)]


def bootstrap(metric, counts, documents, resamples=RESAMPLES, seed=SEED):
    """Resample whole documents; the same draw is used for both routes."""
    members = defaultdict(list)
    for n, document in enumerate(documents):
        members[document].append(n)
    # Sum the counts inside each document once; a resample then adds documents.
    sums = {route: [[sum(column) for column in zip(*(counts[route][n] for n in items))]
                    for items in members.values()] for route in ROUTES}
    rng = random.Random(seed)
    size = len(members)
    scores = {route: [] for route in ROUTES}
    for _ in range(resamples):
        draw = [rng.randrange(size) for _ in range(size)]
        for route in ROUTES:
            scores[route].append(corpus_score(metric, [sums[route][n] for n in draw]))
    result = {route: percentile_interval(scores[route]) for route in ROUTES}
    difference = [d - p for d, p in zip(scores["direct"], scores["pivot"])]
    return result | {"difference": percentile_interval(difference)}


def evaluate(rows, predictions, source, target, resamples=RESAMPLES):
    """`rows` are the frozen items, `predictions` the lines of translate.py."""
    if [row["item_id"] for row in rows] != [line["item_id"] for line in predictions]:
        raise SystemExit("the predictions do not belong to these items")
    outputs = {route: [normalise(line[route]) for line in predictions] for route in ROUTES}
    references = [normalise(row[target]) for row in rows]
    sources = [normalise(row[source]) for row in rows]
    documents = [row["doc_id"] for row in rows]
    result = {"items": len(rows), "documents": len(set(documents)), "resamples": resamples, "scores": {}}
    for name, metric in metrics().items():
        counts = {route: statistics(metric, outputs[route], references) for route in ROUTES}
        scores = {route: round(corpus_score(metric, counts[route]), 2) for route in ROUTES}
        intervals = bootstrap(metric, counts, documents, resamples)
        result["scores"][name] = {
            route: {"score": scores[route], "interval": intervals[route]} for route in ROUTES
        } | {"difference": {"score": round(scores["direct"] - scores["pivot"], 2),
                            "interval": intervals["difference"]},
             "signature": str(metric.get_signature())}
    result["output_checks"] = {
        route: {"empty": sum(not text for text in outputs[route]),
                "copied_source": sum(a == b for a, b in zip(outputs[route], sources)),
                "average_characters": round(sum(map(len, outputs[route])) / len(rows), 1)}
        for route in ROUTES}
    result["reference_average_characters"] = round(sum(map(len, references)) / len(rows), 1)
    result["identical_outputs"] = sum(a == b for a, b in zip(outputs["direct"], outputs["pivot"]))
    result["cut"] = {call: sum(line["cut"][call] for line in predictions)
                     for call in ("direct", "pivot_step1", "pivot_step2")}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", required=True, choices=["ntrex_test", "flores_devtest"])
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("--resamples", type=int, default=RESAMPLES)
    args = parser.parse_args()
    source, target = ("tur", "kmr") if args.reverse else ("kmr", "tur")
    label = f"{args.set}_{source}-{target}"
    rows = load_set(args.set)
    predictions = read_jsonl(RESULTS / "predictions" / f"{label}.jsonl")
    result = {"set": args.set, "direction": f"{source}-{target}", "sacrebleu": sacrebleu.__version__,
              "all_items": evaluate(rows, predictions, source, target, args.resamples)}
    kept = [n for n, row in enumerate(rows) if not row["flags"]]
    if len(kept) < len(rows):
        result["without_flagged_items"] = evaluate(
            [rows[n] for n in kept], [predictions[n] for n in kept], source, target, args.resamples)
    write_json(RESULTS / "metrics" / f"{label}.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
