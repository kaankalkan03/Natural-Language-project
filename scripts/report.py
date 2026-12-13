"""Write the result tables of README.md from the files in results/.

    python scripts/report.py            rewrite the part between the two markers
    python scripts/report.py --check    fail if README.md is not up to date

No number of that part is typed by hand.
"""

import argparse
import json

from common import RESULTS, ROOT, write_text

BEGIN, END = "<!-- results: written by scripts/report.py -->", "<!-- end of results -->"
README = ROOT / "README.md"
SETS = [
    ("ntrex_test_kmr-tur", "NTREX-128, Kurmanji → Turkish"),
    ("flores_devtest_kmr-tur", "FLORES+, Kurmanji → Turkish"),
    ("ntrex_test_tur-kmr", "NTREX-128, Turkish → Kurmanji (diagnostic, not calibrated)"),
]


def load(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def span(entry, digits=2):
    low, high = (f"{value:.{digits}f}" for value in entry["interval"])
    value = entry.get("score", entry.get("share"))
    return f"{value:.{digits}f} [{low}, {high}]"


def percent(entry):
    low, high = (f"{100 * value:.1f}" for value in entry["interval"])
    return f"{100 * entry['share']:.1f}% [{low}, {high}]"


def summary_part():
    metrics = {name: load(RESULTS / "metrics" / f"{name}.json") for name, _ in SETS}
    judge, jev = (load(RESULTS / name / "summary.json") for name in ("judge", "jev"))
    errors, people = load(RESULTS / "error_analysis.json"), load(RESULTS / "calibration.json")
    if not all((*metrics.values(), judge, jev, errors)):
        return []

    def difference(name):
        return span(metrics[name]["all_items"]["scores"]["bleu"]["difference"])

    def share(data, key):
        return f"{100 * data['judge_src'][key]['share']:.1f}%"

    unit, friday, saturday = errors["judge_units"], errors["weekdays"]["Friday"], errors["weekdays"]["Saturday"]
    lines = [
        "### In short", "",
        f"- **Going through English scores slightly higher.** BLEU, direct − pivot: {difference('ntrex_test_kmr-tur')} on "
        f"NTREX-128 and {difference('flores_devtest_kmr-tur')} on FLORES+.",
        f"- **One judge agrees, the other does not.** Claude Opus 5.5 prefers the pivot ({share(judge, 'pivot')} against "
        f"{share(judge, 'direct')}). Jev sees no difference ({share(jev, 'pivot')} against {share(jev, 'direct')}) and sends "
        f"{share(jev, 'review')} of the items to review.",
        f"- **Neither route is good enough to use without a person.** The judge marks {100 * unit['direct']['kept']['share']:.1f}% "
        f"(direct) and {100 * unit['pivot']['kept']['share']:.1f}% (pivot) of the meaning units as kept.",
        f"- **Friday disappears.** Only {friday['right']['direct']} of {friday['items']} Friday sentences keep the day on the "
        f"direct route, and {friday['right']['pivot']} on the pivot; for Saturday it is {saturday['right']['direct']} and "
        f"{saturday['right']['pivot']} of {saturday['items']}.",
    ]
    if not people or not any(row["kind"] == "bilingual" for row in people["judge"].values()):
        lines.append("- **Missing:** no person who reads Kurmanji has checked the judge, so its answers are not calibrated.")
    return lines + [""]


def metrics_part():
    lines = ["### BLEU and chrF++", "",
             "95% intervals from resampled articles. A negative difference means that the English pivot scores higher.", "",
             "| Set | Metric | Direct | English pivot | Direct − pivot |", "|---|---|---|---|---|"]
    checks = ["", "| Set | Items | Same text from both routes | Cut off: direct / pivot step 1 / pivot step 2 |",
              "|---|---|---|---|"]
    for name, title in SETS:
        data = load(RESULTS / "metrics" / f"{name}.json")
        if data is None:
            continue
        result = data["all_items"]
        for key, label in (("bleu", "BLEU"), ("chrf++", "chrF++")):
            score = result["scores"][key]
            lines.append(f"| {title} | {label} | " + " | ".join(
                span(score[part]) for part in ("direct", "pivot", "difference")) + " |")
        cut = result["cut"]
        checks.append(f"| {title} | {result['items']:,} | {result['identical_outputs']} | "
                      f"{cut['direct']} / {cut['pivot_step1']} / {cut['pivot_step2']} |")
    main = load(RESULTS / "metrics" / "ntrex_test_kmr-tur.json")
    clean = main["without_flagged_items"]
    checks += ["", f"Without the {main['all_items']['items'] - clean['items']} flagged test lines the main BLEU difference is "
               f"{span(clean['scores']['bleu']['difference'])}. Signatures: `{main['all_items']['scores']['bleu']['signature']}` "
               f"and `{main['all_items']['scores']['chrf++']['signature']}`."]
    return lines + checks


def probes_part():
    rows = sorted((load(path) for path in (RESULTS / "judge").glob("probes_*_summary.json")),
                  key=lambda row: row["failed_share"])
    if not rows:
        return []
    kinds = {"wrong_number": "Changed number found", "wrong_reference": "Wrong reference not followed",
             "identical": "Same text is a tie", "same_choice_after_swap": "Same choice after A/B swap"}
    lines = ["", "### Choosing the judge (development items)", "",
             "| Model | " + " | ".join(kinds.values()) + " | Failed |", "|---|" + "---|" * (len(kinds) + 1)]
    for row in rows:
        lines.append(f"| `{row['model']}` | " + " | ".join(row["passed"][kind] for kind in kinds)
                     + f" | {100 * row['failed_share']:.1f}% |")
    return lines


def judge_part():
    data = load(RESULTS / "judge" / "summary.json")
    if data is None:
        return []
    lines = ["", f"### LLM judge, {data['items']} items", "",
             "| Answer | Rounds 1 and 2 agree (`judge_src`) | Round 3, reference shown | All three rounds agree (`judge_final`) |",
             "|---|---|---|---|"]
    names = {"direct": "Direct better", "pivot": "English pivot better", "tie": "Tie", "review": "Review",
             "direct_minus_pivot": "Direct − pivot"}
    for key, label in names.items():
        lines.append(f"| {label} | " + " | ".join(
            percent(data[part][key]) for part in ("judge_src", "round3", "judge_final")) + " |")
    lines += ["", f"Judge: `{data['model']}`, effort `{data['effort']}`. Position flips: "
              f"{100 * data['position_flip_share']:.1f}% of the judged pairs; conflicts with round 3: "
              f"{100 * data['conflict_share']:.1f}%; {data['identical']} identical pairs were not judged. "
              f"Sign test on `judge_src`: p = {data['judge_src']['sign_test_p']}."]
    return lines


def jev_part():
    data = load(RESULTS / "jev" / "summary.json")
    if data is None:
        return []
    probes = load(RESULTS / "jev" / "probes_summary.json")
    lines = ["", f"### Jev as a second judge, {data['items']} items", "",
             "| Answer | Rounds 1 and 2 agree | Round 3, reference shown | All three rounds agree |", "|---|---|---|---|"]
    names = {"direct": "Direct better", "pivot": "English pivot better", "tie": "Tie", "review": "Review",
             "direct_minus_pivot": "Direct − pivot"}
    for key, label in names.items():
        lines.append(f"| {label} | " + " | ".join(
            percent(data[part][key]) for part in ("judge_src", "round3", "judge_final")) + " |")
    source = data["agreement_with_llm_judge"]["judge_src"]
    decided, four = source["kappa_decided"], source["kappa_four_answers"]
    lines += ["", f"Judge: `{data['model']}`; an answer with a probability below {data['review_below']} counts as review. "
              f"Agreement with the LLM judge (rounds 1 and 2): Cohen's kappa {four['kappa']:.2f} on all four answers; "
              f"on the {decided['items']} pairs that both decided, "
              + (f"kappa {decided['kappa']:.2f}" if decided["kappa"] is not None else "kappa is not defined")
              + f". Position flips: {100 * data['position_flip_share']:.1f}%. Development probes: "
              f"{probes['wrong_decisions']} wrong decisions, {probes['sent_to_review']} of 25 sent to review."]
    return lines


def calibration_part():
    data = load(RESULTS / "calibration.json")
    if data is None:
        return []
    lines = ["", "### People and the judge", "",
             "| Labels | Form | Compared with | Items | Decided by both | Cohen's kappa, decided | Kappa, four answers |",
             "|---|---|---|---|---|---|---|"]

    def value(entry):
        if entry["kappa"] is None:
            return "not defined"
        return f"{entry['kappa']:.2f}" + (f" [{entry['interval'][0]:.2f}, {entry['interval'][1]:.2f}]" if entry["interval"] else "")

    for name, row in data["judge"].items():
        form = "Kurmanji source" if row["kind"] == "bilingual" else "Turkish reference and English original"
        lines.append(f"| {name} | {form} | `{row['compared_with']}` | {row['items']} | {row['kappa_decided']['items']} | "
                     f"{value(row['kappa_decided'])} | {value(row['kappa_four_answers'])} |")
    for name, row in data["between_people"].items():
        lines.append(f"| {name} | two people | each other | {row['items']} | {row['kappa_decided']['items']} | "
                     f"{value(row['kappa_decided'])} | {value(row['kappa_four_answers'])} |")
    return lines


def render(text):
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise SystemExit("README.md must contain both markers once")
    before, rest = text.split(BEGIN)
    after = rest.split(END)[1]
    body = "\n".join(summary_part() + metrics_part() + probes_part() + judge_part() + jev_part() + calibration_part())
    return f"{before}{BEGIN}\n\n{body}\n\n{END}{after}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = README.read_text(encoding="utf-8")
    new = render(text)
    if args.check and new != text:
        raise SystemExit("README.md is out of date: run python scripts/report.py")
    if not args.check:
        write_text(README, new)


if __name__ == "__main__":
    main()
