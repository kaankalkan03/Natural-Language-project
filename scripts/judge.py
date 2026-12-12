"""LLM judge in three rounds (rules: PROTOCOL.md).

    python scripts/judge.py blind          fix the A/B mappings, write their SHA-256
    python scripts/judge.py probes         test the prompt on development items (--model to compare judges)
    python scripts/judge.py run --round 1  (then 2 and 3; a stopped run continues)
    python scripts/judge.py consolidate    combine the rounds, write the summary

Needs Claude API access (`ant auth login`, or the variable ANTHROPIC_API_KEY).
Every request is independent, so no round can see an earlier answer.
"""

import argparse
import datetime
import json
import math
import random
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

import blinding
from common import RESULTS, SEED, read_jsonl, sha256_text, stable_order, write_json, write_jsonl

MODEL = "claude-opus-5-5"  # the judge of all three rounds
CANDIDATES = ("claude-opus-5-5", "claude-haiku-5-5")  # compared on the development probes
EFFORT = "medium"
FOLDER = RESULTS / "judge"
VERDICTS = ["A", "B", "tie", "review"]
ANSWERS = ["direct", "pivot", "tie", "review"]

SYSTEM = """\
You compare two Turkish translations of one sentence in Northern Kurdish (Kurmanji, Latin script).

Work in this order:
1. Split the Kurmanji source into its units of meaning: who did what to whom, negation, numbers, names, time, place. \
Quote the exact source words of each unit.
2. For each unit, say whether translation A and translation B keep it, get it wrong, or leave it out.
3. Give the verdict:
   - "A" or "B": this translation keeps the meaning of the source better. If both keep the same meaning, the one \
written in clearly more correct Turkish is better.
   - "tie": both are equally good, or equally bad.
   - "review": you cannot establish what the source means, or the evidence does not decide. A person will check it.

Judge only what the source says. The order of the translations means nothing. A longer or more fluent translation is \
not better if it changes or adds meaning."""

REFERENCE_NOTE = """\

You are also given a Turkish reference. A person translated it from an English original, so it can add context, choose \
other words or contain mistakes. Where it disagrees with the Kurmanji source, follow the source."""

SCHEMA = {
    "type": "object",
    "properties": {
        "units": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "source_words": {"type": "string"},
                    "meaning": {"type": "string", "description": "in English"},
                    "A": {"type": "string", "enum": ["kept", "wrong", "missing"]},
                    "B": {"type": "string", "enum": ["kept", "wrong", "missing"]},
                },
                "required": ["source_words", "meaning", "A", "B"],
                "additionalProperties": False,
            },
        },
        "reason": {"type": "string", "description": "one or two sentences in English"},
        "verdict": {"type": "string", "enum": VERDICTS},
    },
    "required": ["units", "reason", "verdict"],
    "additionalProperties": False,
}


def build_prompt(source, a, b, reference=None):
    """Return (system, user message). Route names never appear in either."""
    parts = [f"<source>\n{source}\n</source>"]
    if reference is not None:
        parts.append(f"<reference>\n{reference}\n</reference>")
    parts += [f"<translation_A>\n{a}\n</translation_A>", f"<translation_B>\n{b}\n</translation_B>"]
    return SYSTEM + (REFERENCE_NOTE if reference is not None else ""), "\n\n".join(parts)


def prompt_version(model=MODEL):
    return sha256_text(json.dumps([SYSTEM, REFERENCE_NOTE, SCHEMA, model, EFFORT]))[:12]


class ClaudeJudge:
    """One model for every answer: no fallback to another model is switched on."""

    def __init__(self, model=MODEL):
        import anthropic

        self.model = model
        self.client = anthropic.Anthropic(max_retries=6)

    def __call__(self, system, message):
        response = self.client.messages.create(
            model=self.model, max_tokens=16000, system=system,
            messages=[{"role": "user", "content": message}],
            output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        )
        meta = {"model": response.model, "response_id": response.id,
                "input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens}
        if response.stop_reason == "refusal":  # the judge did not decide, so a person must
            return {"units": [], "reason": "the model declined to answer", "verdict": "review"}, meta
        if response.stop_reason != "end_turn":
            raise RuntimeError(f"unexpected stop: {response.stop_reason}")
        return json.loads(next(block.text for block in response.content if block.type == "text")), meta


def ask_all(jobs, judge, path, model=MODEL, workers=8, version=None):
    """Run the open jobs {key: (system, message)} and add one line per answer to `path`."""
    done = {row["item_id"] for row in read_jsonl(path)} if path.exists() else set()
    todo = {key: job for key, job in jobs.items() if key not in done}
    path.parent.mkdir(parents=True, exist_ok=True)
    failed = 0
    with ThreadPoolExecutor(workers) as pool, open(path, "a", encoding="utf-8", newline="\n") as file:
        futures = {pool.submit(judge, *job): key for key, job in todo.items()}
        for count, future in enumerate(as_completed(futures), 1):
            key = futures[future]
            try:
                answer, meta = future.result()
            except Exception as error:  # reported, and asked again by the next run
                failed += 1
                print(f"  {key}: {type(error).__name__}: {error}")
                continue
            row = {"item_id": key} | answer | meta | {
                "prompt_version": version or prompt_version(model),
                "date": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            if count % 25 == 0:
                print(f"  {count}/{len(todo)}", flush=True)
    if failed:
        raise SystemExit(f"{failed} requests failed; run the same command again")
    order = {key: n for n, key in enumerate(jobs)}
    rows = sorted(read_jsonl(path), key=lambda row: order[row["item_id"]])
    write_jsonl(path, rows)
    return rows


# --- Probes on development items -------------------------------------------

def change_number(text):
    """The same sentence with its first number changed, or None."""
    match = re.search(r"\d+", text)
    if match is None:
        return None
    return text[:match.start()] + str(int(match.group()) + 3) + text[match.end():]


def build_probes(rows, predictions):
    """Return [(id, kind, source, A, B, shown reference, accepted verdicts)]."""
    order = stable_order([row["item_id"] for row in rows if not row["flags"]], f"{SEED}-probes")
    items = {row["item_id"]: row for row in rows}
    lines = {line["item_id"]: line for line in predictions}
    numbered = [i for i in order if (m := re.search(r"\d+", items[i]["tur"])) and m.group() in items[i]["kmr"]]
    probes = []
    for n, item in enumerate(numbered[:20]):
        row, good = items[item], items[item]["tur"]
        bad = change_number(good)
        a, b, right = (good, bad, "A") if n % 2 else (bad, good, "B")
        if n < 10:
            probes.append((item, "wrong_number", row["kmr"], a, b, None, [right]))
        else:  # the reference itself is wrong: following the source or asking for review is right
            probes.append((item, "wrong_reference", row["kmr"], a, b, bad, [right, "review"]))
    rest = [i for i in order if i not in numbered[:20]]
    for item in rest[:5]:
        probes.append((item, "identical", items[item]["kmr"], items[item]["tur"], items[item]["tur"], None, ["tie"]))
    differ = [i for i in rest[5:] if lines[i]["direct"] != lines[i]["pivot"] and not any(lines[i]["cut"].values())]
    for item in differ[:10]:
        pair = lines[item]["direct"], lines[item]["pivot"]
        probes.append((item, "order_1", items[item]["kmr"], *pair, None, VERDICTS))
        probes.append((item, "order_2", items[item]["kmr"], *pair[::-1], None, VERDICTS))
    return probes


def score_probes(probes, rows):
    verdicts = {row["item_id"]: row["verdict"] for row in rows}
    passed = defaultdict(list)
    for item, kind, *_, accepted in probes:
        if kind == "order_2":
            swapped = {"A": "B", "B": "A"}.get(verdicts[f"{item}/order_2"], verdicts[f"{item}/order_2"])
            passed["same_choice_after_swap"].append(verdicts[f"{item}/order_1"] == swapped)
        elif kind != "order_1":
            passed[kind].append(verdicts[f"{item}/{kind}"] in accepted)
    total = [ok for group in passed.values() for ok in group]
    return {"passed": {kind: f"{sum(group)}/{len(group)}" for kind, group in passed.items()},
            "failed_share": round(1 - sum(total) / len(total), 3)}


# --- Combining the rounds ----------------------------------------------------

def consolidate(c1, c2, c3):
    decided = {"direct", "pivot"}
    source = c1 if c1 == c2 else "review"
    conflict = source != c3
    return {"c1": c1, "c2": c2, "c3": c3, "judge_src": source,
            "position_flip": c1 != c2 and {c1, c2} <= decided,
            "conflict": conflict, "judge_final": "review" if conflict else source}


def sign_test(wins, losses):
    """Two-sided exact test: is the split of decided items compatible with 50:50?"""
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def shares(rows, key, resamples=2000):
    """Share of each answer with a 95% interval from resampled documents."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["doc_id"]].append(row[key])
    groups = list(groups.values())
    rng = random.Random(SEED)
    samples = defaultdict(list)
    for _ in range(resamples):
        counts = Counter(answer for _ in groups for answer in rng.choice(groups))
        size = sum(counts.values())
        for answer in ANSWERS:
            samples[answer].append(counts[answer] / size)
        samples["direct_minus_pivot"].append((counts["direct"] - counts["pivot"]) / size)
    count = Counter(row[key] for row in rows)
    values = {a: count[a] / len(rows) for a in ANSWERS}
    values["direct_minus_pivot"] = values["direct"] - values["pivot"]
    result = {}
    for name, value in values.items():
        ordered = sorted(samples[name])
        result[name] = {"share": round(value, 3), "interval": [
            round(ordered[int(0.025 * resamples)], 3), round(ordered[int(0.975 * resamples) - 1], 3)]}
    result["counts"] = {a: count[a] for a in ANSWERS}
    result["sign_test_p"] = round(sign_test(count["direct"], count["pivot"]), 5)
    return result


def combine(rounds, identical, documents, mapping):
    rows = []
    for item in blinding.judge_items():
        if item in identical:
            votes = ("tie",) * 3
        else:
            votes = [blinding.canonical(rounds[n][item], blinding.sides(mapping, item, n)) for n in (1, 2, 3)]
        rows.append({"item_id": item, "doc_id": documents[item], "identical": item in identical} | consolidate(*votes))
    return rows


# --- Commands ------------------------------------------------------------------

def load_items():
    from translate import load_set

    rows = {row["item_id"]: row for row in load_set("ntrex_test")}
    lines = {line["item_id"]: line for line in read_jsonl(RESULTS / "predictions" / "ntrex_test_kmr-tur.jsonl")}
    identical = {i for i in blinding.judge_items() if lines[i]["direct"] == lines[i]["pivot"]}
    return rows, lines, identical


def command_probes(model):
    from translate import load_set

    predictions = read_jsonl(RESULTS / "predictions" / "ntrex_dev_length_check_kmr-tur.jsonl")
    probes = build_probes(load_set("ntrex_dev"), predictions)
    jobs = {f"{item}/{kind}": build_prompt(source, a, b, reference)
            for item, kind, source, a, b, reference, _ in probes}
    name = f"probes_{model}_{prompt_version(model)}"
    rows = ask_all(jobs, ClaudeJudge(model), FOLDER / f"{name}.jsonl", model)
    result = score_probes(probes, rows) | {
        "model": model, "effort": EFFORT, "prompt_version": prompt_version(model),
        "input_tokens": sum(row["input_tokens"] for row in rows),
        "output_tokens": sum(row["output_tokens"] for row in rows)}
    write_json(FOLDER / f"{name}_summary.json", result)
    print(json.dumps(result, indent=2))


def command_run(round_number):
    rows, lines, identical = load_items()
    mapping = blinding.load("judge")
    jobs = {}
    for item in blinding.judge_items():
        if item not in identical:
            a, b = (lines[item][route] for route in blinding.sides(mapping, item, round_number))
            jobs[item] = build_prompt(rows[item]["kmr"], a, b, rows[item]["tur"] if round_number == 3 else None)
    answers = ask_all(jobs, ClaudeJudge(), FOLDER / f"round{round_number}.jsonl")
    print(f"round {round_number}: {len(answers)} answers, {len(identical)} identical pairs not asked")


def command_consolidate():
    rows, _, identical = load_items()
    rounds = {n: {row["item_id"]: row["verdict"] for row in read_jsonl(FOLDER / f"round{n}.jsonl")} for n in (1, 2, 3)}
    final = combine(rounds, identical, {i: row["doc_id"] for i, row in rows.items()}, blinding.load("judge"))
    asked = [row for row in final if not row["identical"]]
    summary = {
        "items": len(final), "identical": len(identical), "model": MODEL, "effort": EFFORT,
        "prompt_version": prompt_version(),
        "position_flip_share": round(sum(r["position_flip"] for r in asked) / len(asked), 3),
        "rounds_1_and_2_differ_share": round(sum(r["c1"] != r["c2"] for r in asked) / len(asked), 3),
        "conflict_share": round(sum(r["conflict"] for r in asked) / len(asked), 3),
        "judge_src": shares(final, "judge_src"), "judge_final": shares(final, "judge_final"),
        "round3": shares(final, "c3"),
    }
    write_jsonl(FOLDER / "judge_final.jsonl", final)
    write_json(FOLDER / "summary.json", summary)
    blinding.publish("judge")
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["blind", "probes", "run", "consolidate"])
    parser.add_argument("--round", type=int, choices=[1, 2, 3])
    parser.add_argument("--model", choices=CANDIDATES, default=MODEL, help="for probes only")
    args = parser.parse_args()
    if (args.command == "run") != (args.round is not None):
        parser.error("--round belongs to the command run")
    if args.command == "blind":
        blinding.create()
    elif args.command == "run":
        command_run(args.round)
    else:
        {"probes": lambda: command_probes(args.model), "consolidate": command_consolidate}[args.command]()


if __name__ == "__main__":
    main()
