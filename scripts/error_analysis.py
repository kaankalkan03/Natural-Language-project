"""Error tables for Kurmanji → Turkish, from the saved translations and judge answers.

    python scripts/error_analysis.py            writes results/error_analysis.json and .md
    python scripts/error_analysis.py --check    fail if they are not up to date

Weekdays, numbers, repeated text and short outputs are counted by rule on all
1,787 test items. The meaning units come from round 1 of the LLM judge, so they
are the judge's opinion. The examples were chosen by hand.
"""

import argparse
import json
import math
import random
import re
from collections import Counter, defaultdict

import blinding
from common import RESULTS, SEED, read_jsonl, write_text
from prepare_data import normalise
from translate import load_set

ROUTES = ("direct", "pivot")
TEXTS = {"direct": "Direct", "pivot_en": "Pivot, saved English", "pivot": "Pivot, Turkish"}
JSON, TABLES = RESULTS / "error_analysis.json", RESULTS / "error_analysis.md"

# Day: forms in the Kurmanji source, in Turkish, in English.
DAYS = {
    "Monday": (r"\bduşem\w*", r"\bpazartesi\w*", "monday"),
    "Tuesday": (r"\bsêşem\w*", r"\bsalı\w*", "tuesday"),
    "Wednesday": (r"\bçarşem\w*", r"\bçarşamba\w*", "wednesday"),
    "Thursday": (r"\bpên[cç]?şem\w*", r"\bperşembe\w*", "thursday"),
    "Friday": (r"\bîn(?:ê|î|iyê|iya|iyan)\b", r"\bcuma(?!rtesi)\w*", "friday"),
    "Saturday": (r"\bşem\w*", r"\bcumartesi\w*", "saturday"),
    "Sunday": (r"\byekşem\w*", r"\bpazar(?!tesi)\w*", "sunday"),
}

# Chosen by hand from the 300 judged items: three where the pivot helps, three where it hurts, two where both fail.
EXAMPLES = [
    ("ntrex-0453", "Pivot better", "The direct route repeats one name until the output limit. Going through English gives a "
                                   "complete sentence."),
    ("ntrex-0825", "Pivot better", "The source uses “security system” for the immune system. The direct route translates it "
                                   "word by word and turns the patient's body into a corpse (*ceset*); the pivot gets both right. "
                                   "Its cells are “alerted”, though, where the English original says “altering”."),
    ("ntrex-0308", "Pivot better", "The direct route reads *pêncşem* (Thursday; *pênc* = five) as “the fifth day”. The pivot "
                                   "keeps the day, but says “Therefore” where the English original has “Before then”."),
    ("ntrex-1855", "Direct better", "Step 1 turns *pireyan* (bridges) into “pigs”, and step 2 translates the wrong word "
                                    "faithfully. Both routes read *şîn dikin* (mourn) as the colour blue."),
    ("ntrex-0205", "Direct better", "The saved English is right (10 inches). Step 2 changes it to 10 centimetres."),
    ("ntrex-1842", "Direct better", "*te* is “you” for one person. English “you” does not show this, and step 2 chooses the "
                                    "plural or polite form (*yanınızda*). This follows from the Kurmanji source; the Turkish "
                                    "reference is worded differently and does not show it."),
    ("ntrex-1584", "Both wrong", "*Roja îniyê* is Friday; both routes say Monday. The pivot also drops the earthquake and the "
                                 "tsunami, and the direct route says that they are expected."),
    ("ntrex-1248", "Both wrong", "*Mayîn* (staying, living) is read as “mining” on both routes."),
]


def lower(text):
    return text.replace("İ", "i").replace("I", "ı").lower()


def days_in(text, language):
    """The weekdays named in a text; language is 0 (Kurmanji), 1 (Turkish) or 2 (English)."""
    text = text.lower() if language != 1 else lower(text)
    return {day for day, forms in DAYS.items() if re.search(forms[language], text)}


def wilson(hits, n, z=1.96):
    """95% interval of a share; it treats the sentences as independent."""
    if n == 0:
        return None
    share, scale = hits / n, 1 + z * z / n
    middle, half = share + z * z / (2 * n), z * math.sqrt(share * (1 - share) / n + z * z / (4 * n * n))
    return [round(max(0.0, (middle - half) / scale), 3), round(min(1.0, (middle + half) / scale), 3)]


def weekdays(rows, lines):
    """Sentences in which source, reference and English original name the same single day."""
    result = {day: {"items": 0, "right": Counter(), "outcome": defaultdict(Counter)} for day in DAYS}
    for row in rows:
        day = days_in(row["kmr"], 0)
        if len(day) != 1 or days_in(row["tur"], 1) != day or days_in(row["eng"], 2) != day:
            continue
        day = day.pop()
        result[day]["items"] += 1
        for text in TEXTS:
            found = days_in(lines[row["item_id"]][text], 2 if text == "pivot_en" else 1)
            result[day]["right"][text] += found == {day}
            kind = "right" if found == {day} else "another day" if found else "no weekday"
            result[day]["outcome"][text][kind] += 1
    return {day: {"items": value["items"], "right": {text: value["right"][text] for text in TEXTS},
                  "interval": {text: wilson(value["right"][text], value["items"]) for text in TEXTS},
                  "outcome": {text: {kind: value["outcome"][text][kind]
                                     for kind in ("right", "another day", "no weekday")} for text in TEXTS}}
            for day, value in result.items()}


def numbers(text):
    return Counter(number.replace(",", ".") for number in re.findall(r"\d+(?:[.,]\d+)*", text))


def repeats(text):
    """True if one to five words follow each other four times in a row."""
    words = text.lower().split()
    return any(all(words[start + n] == words[start + n % size] for n in range(4 * size))
               for size in range(1, 6) for start in range(len(words) - 4 * size + 1))


def surface(rows, lines):
    needed = {row["item_id"]: numbers(row["kmr"]) & numbers(row["tur"]) for row in rows}
    result = {"numbers": sum(sum(n.values()) for n in needed.values())}
    for text in TEXTS:
        out = {item: lines[item][text] for item in needed}
        result[text] = {"numbers_kept": sum(sum((n & numbers(out[item])).values()) for item, n in needed.items()),
                        "repeated_text": sum(map(repeats, out.values()))}
        if text in ROUTES:
            result[text]["under_half_of_reference"] = sum(len(out[r["item_id"]]) < len(r["tur"]) / 2 for r in rows)
    return result


def units(rows, resamples=2000):
    """Meaning units that the judge marked in round 1, per route, with document bootstrap intervals."""
    documents = {row["item_id"]: row["doc_id"] for row in rows}
    mapping = blinding.load("judge")
    groups = defaultdict(lambda: {route: Counter() for route in ROUTES})
    for answer in read_jsonl(RESULTS / "judge" / "round1.jsonl"):
        for side, route in zip("AB", blinding.sides(mapping, answer["item_id"], 1)):
            groups[documents[answer["item_id"]]][route].update(unit[side] for unit in answer["units"])
    groups = list(groups.values())

    def shares(sample):
        total = {route: sum((group[route] for group in sample), Counter()) for route in ROUTES}
        size = {route: sum(total[route].values()) for route in ROUTES}
        return size, {route: {mark: total[route][mark] / size[route] for mark in ("kept", "wrong", "missing")}
                      for route in ROUTES}

    size, value = shares(groups)
    rng = random.Random(SEED)
    draws = [shares(rng.choices(groups, k=len(groups)))[1] for _ in range(resamples)]

    def entry(get):
        ordered = sorted(map(get, draws))
        return {"share": round(get(value), 3), "interval": [round(ordered[int(0.025 * resamples)], 3),
                                                            round(ordered[int(0.975 * resamples) - 1], 3)]}

    result = {"units": size["direct"]}
    for route in ROUTES:
        result[route] = {mark: entry(lambda v: v[route][mark]) for mark in ("kept", "wrong", "missing")}
    result["difference"] = {mark: entry(lambda v: v["direct"][mark] - v["pivot"][mark])
                            for mark in ("kept", "wrong", "missing")}
    return result


def first_step(rows, lines):
    """The saved English of the pivot against the English original."""
    from sacrebleu.metrics import BLEU, CHRF

    outputs = [normalise(lines[row["item_id"]]["pivot_en"]) for row in rows]
    references = [[normalise(row["eng"]) for row in rows]]
    return {"bleu": round(BLEU(tokenize="13a").corpus_score(outputs, references).score, 2),
            "chrf++": round(CHRF(word_order=2).corpus_score(outputs, references).score, 2)}


def chrf_against_judge(rows, lines):
    """Does sentence chrF++ prefer the route that the judge chose in all three rounds?"""
    from sacrebleu.metrics import CHRF

    metric, rows = CHRF(word_order=2), {row["item_id"]: row for row in rows}
    same = other = equal = 0
    for answer in read_jsonl(RESULTS / "judge" / "judge_final.jsonl"):
        if answer["judge_final"] not in ROUTES:
            continue
        item = answer["item_id"]
        score = {route: metric.sentence_score(normalise(lines[item][route]), [normalise(rows[item]["tur"])]).score
                 for route in ROUTES}
        if score["direct"] == score["pivot"]:
            equal += 1
        elif max(score, key=score.get) == answer["judge_final"]:
            same += 1
        else:
            other += 1
    return {"items": same + other + equal, "same_route": same, "other_route": other, "equal_score": equal}


def analyse():
    rows = load_set("ntrex_test")
    lines = {line["item_id"]: line for line in read_jsonl(RESULTS / "predictions" / "ntrex_test_kmr-tur.jsonl")}
    return rows, lines, {
        "items": len(rows), "weekdays": weekdays(rows, lines), "surface": surface(rows, lines), "judge_units": units(rows),
        "pivot_step1_against_english_original": first_step(rows, lines), "chrf_against_judge": chrf_against_judge(rows, lines)}


def percent(entry):
    return f"{100 * entry['share']:.1f}% [{100 * entry['interval'][0]:.1f}, {100 * entry['interval'][1]:.1f}]"


def cell(text, limit=260):
    text = text.replace("|", "\\|")
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"


def render(rows, lines, data):
    by_id = {row["item_id"]: row for row in rows}
    friday = data["weekdays"]["Friday"]
    out = ["# Error analysis, Kurmanji → Turkish", "",
           "Written by `scripts/error_analysis.py`; do not edit by hand. The rules are in that file.", "",
           "## 1. Weekdays", "",
           "Sentences in which the Kurmanji source, the Turkish reference and the English original name the same single day. "
           "An output is right if it names that day and no other.", "",
           "| Day | Sentences | " + " | ".join(TEXTS.values()) + " |", "|---|---|" + "---|" * len(TEXTS)]
    for day, value in data["weekdays"].items():
        out.append(f"| {day} | {value['items']} | " + " | ".join(str(value["right"][text]) for text in TEXTS) + " |")
    out += ["", f"**Friday is almost always lost, Saturday is not.** What the {friday['items']} Friday sentences became:", "",
            "| Output | Right | Another day | No weekday (for example “today”) | Right, 95% interval |", "|---|---|---|---|---|"]
    for text, label in TEXTS.items():
        value, (low, high) = friday["outcome"][text], friday["interval"][text]
        out.append(f"| {label} | {value['right']} | {value['another day']} | {value['no weekday']} | "
                   f"{100 * friday['right'][text] / friday['items']:.1f}% [{100 * low:.1f}, {100 * high:.1f}] |")
    out += ["", "The day is already wrong in the saved English, so the mistake comes from reading Kurmanji and English does not "
                "repair it. The interval (Wilson) treats sentences as independent; some come from the same article."]
    unit = data["judge_units"]
    out += ["", "## 2. What happens to the meaning", "",
            f"Round 1 of the LLM judge split each source into units of meaning ({unit['units']:,} in 296 sentences) and marked "
            "them for each translation without knowing the route. Intervals: resampled articles. These marks are the judge's "
            "opinion; no Kurmanji reader has checked them.", "",
            "| Unit | Direct | English pivot | Direct − pivot |", "|---|---|---|---|"]
    for mark in ("kept", "wrong", "missing"):
        out.append(f"| {mark} | " + " | ".join(percent(unit[part][mark]) for part in (*ROUTES, "difference")) + " |")
    checks, step = data["surface"], data["pivot_step1_against_english_original"]
    out += ["", "## 3. Checks by rule, all test items", "",
            "| Check | " + " | ".join(TEXTS.values()) + " |", "|---|" + "---|" * len(TEXTS),
            f"| Numbers kept, of {checks['numbers']} that source and reference share | "
            + " | ".join(str(checks[text]["numbers_kept"]) for text in TEXTS) + " |",
            "| Outputs that repeat the same words at least four times in a row | "
            + " | ".join(str(checks[text]["repeated_text"]) for text in TEXTS) + " |",
            f"| Outputs shorter than half of the reference | {checks['direct']['under_half_of_reference']} | – | "
            f"{checks['pivot']['under_half_of_reference']} |",
            "", f"The saved English of the pivot scores BLEU {step['bleu']} and chrF++ {step['chrf++']} against the English "
            "original. These values are not comparable with the Turkish scores, because the language is different."]
    match = data["chrf_against_judge"]
    out += ["", f"On the {match['items']} judged pairs where all three rounds of the judge chose the same route, sentence chrF++ "
                f"prefers that route in {match['same_route']} and the other one in {match['other_route']}. One sentence score is "
                "therefore weak evidence of meaning."]
    out += ["", "## 4. Examples", "",
            "Chosen by hand from the judged items to show different kinds of error, so they are not a random sample. The comments "
            "were drafted with an AI assistant from the English original, the Turkish reference and the judge's notes; no "
            "Kurmanji reader has checked them. Two team members reviewed the examples (see `contributions/`), and four comments were "
            "completed after that.", ""]
    for item, kind, comment in EXAMPLES:
        row, line = by_id[item], lines[item]
        out += [f"**{item}: {kind.lower()}.** {comment}", "", "| | |", "|---|---|",
                f"| Kurmanji | {cell(row['kmr'])} |", f"| English original | {cell(row['eng'])} |",
                f"| Turkish reference | {cell(row['tur'])} |", f"| Direct | {cell(line['direct'])} |",
                f"| Pivot, step 1 | {cell(line['pivot_en'])} |", f"| Pivot, step 2 | {cell(line['pivot'])} |", ""]
    return "\n".join(out).rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows, lines, data = analyse()
    new = {JSON: json.dumps(data, ensure_ascii=False, indent=2) + "\n", TABLES: render(rows, lines, data)}
    for path, text in new.items():
        if not args.check:
            write_text(path, text)
        elif not path.exists() or path.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{path.name} is out of date: run python scripts/error_analysis.py")


if __name__ == "__main__":
    main()
