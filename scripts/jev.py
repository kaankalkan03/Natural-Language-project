"""Jev (TypeSafe AI) as a second judge next to the LLM judge (rules: PROTOCOL.md, Changes).

    TYPESAFE_API_KEY=... python scripts/jev.py probes     the development probes of judge.py
    TYPESAFE_API_KEY=... python scripts/jev.py run        three rounds on the same 300 items
    python scripts/jev.py compare                         summary and agreement with the LLM judge

Jev does not write text. It returns a probability for each option, so an
answer below a fixed probability is sent to a person ("review").
"""

import argparse
import json
import os
import time
import urllib.error
import urllib.request

import blinding
from calibrate import agreement
from common import RESULTS, read_jsonl, sha256_text, write_json, write_jsonl
from judge import ask_all, build_probes, combine, load_items, score_probes, shares

ENDPOINT = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-latest"  # the version that answered is stored with every answer
REVIEW_BELOW = 0.67  # the example value of the TypeSafe documentation, not tuned here
FOLDER = RESULTS / "jev"

INSTRUCTIONS = (
    "Which Turkish translation keeps the meaning of the Kurmanji (Northern Kurdish) source better? Compare who did what "
    "to whom, negation, numbers, names, time and place. If both keep the same meaning, prefer clearly more correct "
    "Turkish. The order of the translations means nothing, and a longer or more fluent translation is not better if it "
    "changes or adds meaning."
)
REFERENCE_NOTE = (
    " The Turkish reference was translated by a person from an English original; where it disagrees with the Kurmanji "
    "source, follow the source."
)
OPTIONS = {
    "A": "translation_A keeps the meaning of the source better",
    "B": "translation_B keeps the meaning of the source better",
    "tie": "both translations are equally good or equally bad",
}


def version():
    return sha256_text(json.dumps([INSTRUCTIONS, REFERENCE_NOTE, OPTIONS, REVIEW_BELOW]))[:12]


def build_request(source, a, b, reference=None):
    state = {"source_kurmanji": source, "translation_A": a, "translation_B": b}
    if reference is not None:
        state["reference_turkish"] = reference
    question = {"type": "choice", "criteria": OPTIONS,
                "instructions": INSTRUCTIONS + (REFERENCE_NOTE if reference is not None else "")}
    return state, question


def read_answer(data):
    """Return (answer, meta) from one response; low probability becomes review."""
    given = data["answers"]["better"]
    probabilities = {key: float(given["probabilities"][key]) for key in OPTIONS}
    choice = given["choice"]
    if choice not in OPTIONS:
        raise ValueError(f"unknown option {choice!r}")
    verdict = choice if probabilities[choice] >= REVIEW_BELOW else "review"
    return ({"verdict": verdict, "choice": choice, "probabilities": probabilities, "confidence": given["confidence"]},
            {"model": data["model"], "input_tokens": data["usage"]["input_tokens"],
             "output_tokens": data["usage"]["output_tokens"]})


class Jev:
    def __init__(self):
        self.key = os.environ.get("TYPESAFE_API_KEY")
        if not self.key:
            raise SystemExit("set TYPESAFE_API_KEY first")

    def __call__(self, state, question, attempts=6):
        body = json.dumps({"model": MODEL, "state": state, "questions": {"better": question}}).encode("utf-8")
        request = urllib.request.Request(ENDPOINT, data=body, headers={
            "Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
            "User-Agent": "coe025-translation-judge"})
        for attempt in range(attempts):
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    return read_answer(json.load(response))
            except urllib.error.HTTPError as error:
                if error.code not in (429, 500, 502, 503, 529) or attempt == attempts - 1:
                    raise RuntimeError(f"HTTP {error.code}") from None
            except urllib.error.URLError:
                if attempt == attempts - 1:
                    raise
            time.sleep(2 ** attempt)


def ask(jobs, path):
    rows = ask_all(jobs, Jev(), path, version=version())
    models = {row["model"] for row in rows}
    if len(models) != 1:
        raise SystemExit(f"more than one model version answered: {sorted(models)}")
    return rows


def command_probes():
    from translate import load_set

    predictions = read_jsonl(RESULTS / "predictions" / "ntrex_dev_length_check_kmr-tur.jsonl")
    probes = build_probes(load_set("ntrex_dev"), predictions)
    jobs = {f"{item}/{kind}": build_request(source, a, b, reference)
            for item, kind, source, a, b, reference, _ in probes}
    rows = ask(jobs, FOLDER / "probes.jsonl")
    # A wrong answer and an answer sent to a person are different things.
    verdicts = {row["item_id"]: row["verdict"] for row in rows}
    checked = [(f"{item}/{kind}", accepted) for item, kind, *_, accepted in probes if not kind.startswith("order")]
    result = score_probes(probes, rows) | {
        "model": rows[0]["model"], "prompt_version": version(), "review_below": REVIEW_BELOW,
        "sent_to_review": sum(verdicts[key] == "review" for key, _ in checked),
        "wrong_decisions": sum(verdicts[key] != "review" and verdicts[key] not in accepted for key, accepted in checked)}
    write_json(FOLDER / "probes_summary.json", result)
    print(json.dumps(result, indent=2))


def command_run():
    rows, lines, identical = load_items()
    mapping = blinding.load("judge")  # the same A/B order as for the LLM judge
    for number in (1, 2, 3):
        jobs = {}
        for item in blinding.judge_items():
            if item not in identical:
                a, b = (lines[item][route] for route in blinding.sides(mapping, item, number))
                jobs[item] = build_request(rows[item]["kmr"], a, b, rows[item]["tur"] if number == 3 else None)
        answers = ask(jobs, FOLDER / f"round{number}.jsonl")
        print(f"round {number}: {len(answers)} answers")


def command_compare():
    rows, _, identical = load_items()
    stored = {n: read_jsonl(FOLDER / f"round{n}.jsonl") for n in (1, 2, 3)}
    rounds = {n: {row["item_id"]: row["verdict"] for row in stored[n]} for n in stored}
    final = combine(rounds, identical, {i: row["doc_id"] for i, row in rows.items()}, blinding.load("judge"))
    llm = {row["item_id"]: row for row in read_jsonl(RESULTS / "judge" / "judge_final.jsonl")}
    asked = [row for row in final if not row["identical"]]
    both = {key: agreement([(llm[row["item_id"]][key], row[key]) for row in asked]) for key in ("judge_src", "c3")}
    wanted = ("items", "kappa_decided", "kappa_four_answers", "agreement_all")
    summary = {
        "items": len(final), "identical": len(identical), "model": stored[1][0]["model"], "prompt_version": version(),
        "review_below": REVIEW_BELOW,
        "low_probability_share": {f"round{n}": round(sum(r["verdict"] == "review" for r in stored[n]) / len(stored[n]), 3)
                                  for n in stored},
        "position_flip_share": round(sum(r["position_flip"] for r in asked) / len(asked), 3),
        "conflict_share": round(sum(r["conflict"] for r in asked) / len(asked), 3),
        "judge_src": shares(final, "judge_src"), "judge_final": shares(final, "judge_final"), "round3": shares(final, "c3"),
        "agreement_with_llm_judge": {key: {name: value[name] for name in wanted} for key, value in both.items()},
        "input_tokens": sum(row["input_tokens"] for n in stored for row in stored[n]),
    }
    write_jsonl(FOLDER / "jev_final.jsonl", final)
    write_json(FOLDER / "summary.json", summary)
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = {"probes": command_probes, "run": command_run, "compare": command_compare}
    parser.add_argument("command", choices=list(commands))
    commands[parser.parse_args().command]()


if __name__ == "__main__":
    main()
