# Kurmanji → Turkish machine translation: direct or through English?

COE025 Natural Language Processing, Project 4, Group 8.

We translate Northern Kurdish (Kurmanji, `kmr_Latn`) into Turkish (`tur_Latn`) with one multilingual model,
[`facebook/nllb-200-distilled-600M`](https://huggingface.co/facebook/nllb-200-distilled-600M), in two ways: **directly**,
and **through English**. Only the route changes; the model, the sentences and the decoding settings stay the same.

> **Not done:** the course asks for a reviewer who reads both languages. No person who reads Kurmanji has labelled our items, so
> the judge is **not calibrated** against a bilingual reader. See [Limitations](#limitations).

## Who needs it

**The reader.** Someone who reads Turkish but not Kurmanji and has to know what a Kurmanji text says: for example a news editor
who receives a local report, or an aid worker who receives a message after an earthquake. Our test sentences are news, so the
results speak for the first case. We did not interview users.

**Why this direction is hard.** Both languages are used in the same country, but direct parallel data are scarce. On 14 December
2026 the [OPUS](https://opus.nlpl.eu/) collection listed 319 sentence pairs for Kurmanji–Turkish (`kmr`–`tr`) and 399,888 for
Kurdish–Turkish (`ku`–`tr`, where the Kurdish variety is not separated), against 276.5 million for English–Turkish. That is
why a route through English is a serious option and not only a detour.

**What counts as success.** The day, the place, the numbers, and who did what to whom must survive. A translation that reads
well but moves an event from Friday to Monday is a failure for this reader.

**The question.** With the same model and the same sentences, does it help to go through English?

## Results

<!-- results: written by scripts/report.py -->

### In short

- **Going through English scores slightly higher.** BLEU, direct − pivot: -0.65 [-0.94, -0.29] on NTREX-128 and -0.59 [-1.18, 0.01] on FLORES+.
- **One judge agrees, the other does not.** Claude Opus 5.5 prefers the pivot (40.3% against 25.7%). Jev sees no difference (16.7% against 17.0%) and sends 65.0% of the items to review.
- **Neither route is good enough to use without a person.** The judge marks 57.9% (direct) and 63.3% (pivot) of the meaning units as kept.
- **Friday disappears.** Only 1 of 27 Friday sentences keep the day on the direct route, and 1 on the pivot; for Saturday it is 37 and 39 of 39.
- **Missing:** no person who reads Kurmanji has checked the judge, so its answers are not calibrated.

### BLEU and chrF++

95% intervals from resampled articles. A negative difference means that the English pivot scores higher.

| Set | Metric | Direct | English pivot | Direct − pivot |
|---|---|---|---|---|
| NTREX-128, Kurmanji → Turkish | BLEU | 8.12 [7.45, 8.83] | 8.77 [8.08, 9.45] | -0.65 [-0.94, -0.29] |
| NTREX-128, Kurmanji → Turkish | chrF++ | 33.91 [33.03, 34.78] | 35.28 [34.41, 36.18] | -1.37 [-1.70, -1.03] |
| FLORES+, Kurmanji → Turkish | BLEU | 10.65 [9.84, 11.48] | 11.24 [10.42, 12.12] | -0.59 [-1.18, 0.01] |
| FLORES+, Kurmanji → Turkish | chrF++ | 37.16 [36.28, 37.96] | 37.99 [37.02, 38.94] | -0.83 [-1.40, -0.22] |
| NTREX-128, Turkish → Kurmanji (diagnostic, not calibrated) | BLEU | 6.29 [5.81, 6.78] | 6.83 [6.32, 7.35] | -0.54 [-0.81, -0.29] |
| NTREX-128, Turkish → Kurmanji (diagnostic, not calibrated) | chrF++ | 32.13 [31.34, 32.90] | 33.08 [32.30, 33.79] | -0.95 [-1.25, -0.66] |

| Set | Items | Same text from both routes | Cut off: direct / pivot step 1 / pivot step 2 |
|---|---|---|---|
| NTREX-128, Kurmanji → Turkish | 1,787 | 32 | 8 / 2 / 0 |
| FLORES+, Kurmanji → Turkish | 1,012 | 5 | 8 / 0 / 1 |
| NTREX-128, Turkish → Kurmanji (diagnostic, not calibrated) | 1,787 | 35 | 43 / 3 / 23 |

Without the 13 flagged test lines the main BLEU difference is -0.62 [-0.94, -0.26]. Signatures: `nrefs:1|case:mixed|eff:no|tok:13a|smooth:exp|version:2.6.0` and `nrefs:1|case:mixed|eff:yes|nc:6|nw:2|space:no|version:2.6.0`.

### Choosing the judge (development items)

| Model | Changed number found | Wrong reference not followed | Same text is a tie | Same choice after A/B swap | Failed |
|---|---|---|---|---|---|
| `claude-opus-5-5` | 10/10 | 10/10 | 5/5 | 10/10 | 0.0% |
| `claude-haiku-5-5` | 10/10 | 10/10 | 5/5 | 9/10 | 2.9% |

### LLM judge, 300 items

| Answer | Rounds 1 and 2 agree (`judge_src`) | Round 3, reference shown | All three rounds agree (`judge_final`) |
|---|---|---|---|
| Direct better | 25.7% [20.5, 30.6] | 28.3% [22.9, 33.8] | 23.0% [18.0, 28.1] |
| English pivot better | 40.3% [34.1, 47.1] | 43.0% [36.7, 49.7] | 36.3% [29.8, 43.3] |
| Tie | 17.3% [13.0, 21.8] | 28.3% [23.3, 33.5] | 14.3% [10.5, 18.4] |
| Review | 16.7% [12.6, 21.2] | 0.3% [0.0, 1.1] | 26.3% [21.2, 31.7] |
| Direct − pivot | -14.7% [-25.4, -4.4] | -14.7% [-25.9, -4.2] | -13.3% [-23.6, -3.3] |

Judge: `claude-opus-5-5`, effort `medium`. Position flips: 1.0% of the judged pairs; conflicts with round 3: 26.4%; 4 identical pairs were not judged. Sign test on `judge_src`: p = 0.00216.

### Jev as a second judge, 300 items

| Answer | Rounds 1 and 2 agree | Round 3, reference shown | All three rounds agree |
|---|---|---|---|
| Direct better | 17.0% [12.6, 21.8] | 25.3% [20.1, 30.8] | 15.7% [11.4, 20.4] |
| English pivot better | 16.7% [11.9, 21.6] | 25.7% [20.1, 31.5] | 15.3% [10.9, 20.0] |
| Tie | 1.3% [0.3, 2.7] | 2.0% [0.7, 3.6] | 1.3% [0.3, 2.7] |
| Review | 65.0% [59.3, 70.5] | 47.0% [41.9, 52.2] | 67.7% [62.0, 73.0] |
| Direct − pivot | 0.3% [-7.2, 7.7] | -0.3% [-10.0, 9.4] | 0.3% [-6.8, 7.5] |

Judge: `jev-1.14.0`; an answer with a probability below 0.67 counts as review. Agreement with the LLM judge (rounds 1 and 2): Cohen's kappa 0.25 on all four answers; on the 89 pairs that both decided, kappa 0.82. Position flips: 0.7%. Development probes: 0 wrong decisions, 0 of 25 sent to review.

<!-- end of results -->

## Error analysis

[`results/error_analysis.md`](results/error_analysis.md) has the full tables: weekdays, meaning units, numbers, repeated text,
and eight examples with the source, both translations and the saved English.

- **Friday.** *Roja îniyê* becomes “Monday”, “today” or nothing. The day is already wrong in the saved English, so the model
  fails when it reads Kurmanji, and a detour through English cannot repair that.
- **Where English helps.** The direct route sometimes repeats one phrase until the output limit, or translates word by word
  (*pêncşem*, Thursday, as “the fifth day”). The pivot does this less often.
- **Where English hurts.** A wrong English word is translated faithfully (*pireyan*, bridges → “pigs” → *domuz*). Information that
  English does not show is lost: *te* is “you” for one person, and the pivot can answer with the plural or polite form.

## Why these metrics

- **BLEU is only a baseline,** the minimum that we report. It counts exact word sequences. Turkish puts much of its grammar into suffixes, so a correct stem with
  another correct ending counts as a wrong word, and there is only one reference. We use BLEU to compare two routes on the same
  sentences, not to say how good a translation is, and never across languages.
- **chrF++ for word forms.** It compares characters and short word sequences, so a nearly correct word form earns part of the
  credit. This suits Turkish better, but it still measures surface form: a fluent sentence with the wrong day can score well. On
  single sentences it often disagrees with the judge (section 3 of the error analysis).
- **An LLM judge for meaning.** It reads the Kurmanji source, not only the reference, and has to name the units of meaning before
  it decides. Three rounds (first order, swapped order, with the reference) show whether it follows the position or the
  reference. “Review” is an allowed answer, because a forced choice would hide doubt.
- **Jev as a second judge.** Jev (TypeSafe AI) is a judge model that returns a probability with each answer. It shows whether the
  result depends on one judge. It can also hold back: we count an answer below a probability of 0.67 as “review”.
- **Cohen's kappa for agreement.** With few possible answers, two raters often agree by chance. Kappa removes that share; plain
  agreement does not. We report it on all four answers (direct, pivot, tie, review) and on the pairs where both raters chose a
  route.
- **Intervals from whole articles.** Sentences of one article share names and topic, so they are not independent. We resample
  articles and keep both translations of a sentence together.
- **Not used:** learned metrics such as COMET. We know of no check of their quality for Kurmanji sources, so they would need
  the same human calibration that we are missing.

## Limitations

- **No bilingual calibration.** This required step is missing. We cannot say how often the judge understands Kurmanji
  correctly, and its preference for the pivot is an unconfirmed model opinion. The form is ready (`eval/form_bilingual.csv`, 100
  items; the first 40 are a valid smaller sample). Its A/B order is secret and fixed by a published SHA-256 value, so a
  Kurmanji reader can still fill it in without seeing which route is which.
- **No human labels at all.** We also prepared a form for people who read only Turkish (`eval/form_turkish.csv`). It could not
  replace the bilingual reader, and we have no independent answers to it, so the results contain none.
- **The two judges do not agree on the result.** Where both decide, they mostly choose the same route, but Jev leaves two thirds
  of the items open and shows no advantage for either side.
- **Both test sets were translated from English.** Such text may be easier to carry through English, which would favour the
  pivot. We have no test set that was written in Kurmanji.
- **One small model, one domain.** Everything is `nllb-200-distilled-600M` on news and encyclopedic text in Latin script. Larger
  models and commercial systems were not tested.
- **The reverse direction is only a diagnostic.** Turkish → Kurmanji has BLEU and chrF++, no judge and no reader.
- **The references are not perfect.** NTREX-128 has typing errors and gaps in the Kurmanji lines. We removed or repaired the
  clear cases and flagged others, but no Kurmanji reader checked the rest.
- **Small counts.** The weekday table has 27 Friday sentences. The finding is clear, but it describes this model on this test
  set. FLORES+ has too few such sentences to repeat the check.

## Data

| Set | Use | Size | Source |
|---|---|---|---|
| NTREX-128 `kmr` / `tur` / `eng` | Main test set | 1,787 sentences, 110 news articles | [MicrosoftTranslator/NTREX](https://github.com/MicrosoftTranslator/NTREX), commit `468c6b6`, CC BY-SA 4.0 |
| NTREX-128, other articles | Development (output length, judge prompt) | 206 sentences, 13 articles | same |
| FLORES+ devtest | Second test set, automatic metrics only | 1,012 sentences | [openlanguagedata/flores_plus](https://huggingface.co/datasets/openlanguagedata/flores_plus), gated |

[`data/README.md`](data/README.md) describes every file. The raw NTREX files and the cleaned data are both in `data/`.
FLORES+ text is not, because its card asks users not to republish it; `scripts/fetch_flores.py` downloads it with your own access token, and the repository keeps sentence IDs and
SHA-256 values.

**Cleaning.** The published Kurmanji file mixes seven characters for quotation marks and apostrophes (for example
```` ``baş`` ```` and `` Ross`ê ``). `scripts/prepare_data.py` unifies them, removes stray spaces, and flags lines whose
numbers, length or content do not fit the Turkish and English versions. All 40 flagged lines were read one by one; the
decisions and reasons are in `data/cleaning_decisions.tsv`. Four lines were removed (a misaligned pair, a mostly
untranslated line, a duplicate, and a French sentence), two typing errors were repaired, and 15 lines stayed with a flag.
The decisions were drafted with an AI assistant and compare the Kurmanji line with the Turkish and English ones; where the
intended Kurmanji word was not certain, the text was left as it is. Every change is in `data/cleaning_log.jsonl`.

## Reproduce

```
python scripts/prepare_data.py     # clean, split and freeze the data (standard library only)
python -m unittest                 # tests, including a rebuild of the frozen files
```

The translations run on a GPU: open `notebooks/run_baselines.ipynb` in Google Colab and run it from top to bottom. Then:

```
pip install -r requirements.txt
python scripts/score.py --set ntrex_test             # add --reverse for Turkish → Kurmanji
python scripts/judge.py probes                       # needs Claude API access; also run, with --round 1, 2 and 3
python scripts/judge.py consolidate
python scripts/jev.py probes                         # needs TYPESAFE_API_KEY; then run and compare
python scripts/calibrate.py kappa
python scripts/error_analysis.py                     # writes results/error_analysis.md
python scripts/report.py                             # writes the tables above
```

## What is in this repository

| Path | Content |
|---|---|
| `PROTOCOL.md` | Evaluation rules, fixed before the first translation |
| `data/README.md` | Sources, licences, file formats and cleaning counts |
| `data/flores_plus/devtest_index.jsonl` | IDs, article addresses and SHA-256 values of FLORES+, without its text |
| `data/raw/ntrex/` | NTREX-128 files as published, with their licence and SHA-256 values |
| `data/clean/ntrex.jsonl` | Cleaned sentences with article IDs and flags |
| `data/cleaning_decisions.tsv`, `data/cleaning_log.jsonl` | Decision for every flagged line; log of every change |
| `data/frozen/` | Development, test and judge item lists, and a manifest with SHA-256 values |
| `scripts/common.py` | Paths, files and hashing used by the other scripts |
| `scripts/prepare_data.py` | Cleaning, splitting by article, freezing |
| `scripts/translate.py` | The direct and the pivot route |
| `scripts/fetch_flores.py` | FLORES+ download |
| `scripts/score.py` | BLEU and chrF++ with bootstrap intervals over articles |
| `scripts/blinding.py` | Secret A/B order for the judge and for the forms |
| `scripts/judge.py` | LLM judge: probes, three rounds, combination of the rounds |
| `scripts/jev.py` | Jev as a second judge, and its agreement with the LLM judge |
| `scripts/calibrate.py` | Blind forms for people, Cohen's kappa |
| `scripts/error_analysis.py` | Error tables: weekdays, meaning units, rule checks, examples |
| `scripts/report.py` | Writes the result tables of this README |
| `results/predictions/`, `results/runs/` | Both translations and the English step for every item; one run record per run |
| `results/output_length.json` | Output limit chosen on the development items |
| `results/metrics/` | Scores with intervals and signatures |
| `results/judge/` | Answers of the judge, probes and summaries |
| `results/jev/` | The same for Jev |
| `results/error_analysis.md`, `results/error_analysis.json` | Error tables and the numbers behind them |
| `eval/` | Blind forms for people, the SHA-256 values of the A/B mappings, and each mapping once its judgments are complete |
| `contributions/` | What each member did, one file per person |
| `notebooks/run_baselines.ipynb` | Colab notebook for all translation runs |
| `tests/` | Unit tests |
| `requirements.txt`, `requirements-translate.txt` | Pinned packages for scoring and for translation |
| `.gitattributes`, `.gitignore` | Line endings (raw files stay unchanged); files that are never committed |
| `LICENSE` | MIT licence for our code |

## Licences

Our code is under the MIT licence (`LICENSE`). Everything in `data/raw/ntrex/`, `data/clean/` and `data/frozen/` comes from
NTREX-128 and stays under CC BY-SA 4.0. The NLLB weights are published under CC BY-NC 4.0 and are not part of this
repository.
