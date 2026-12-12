# Kurmanji → Turkish machine translation: direct or through English?

COE025 Natural Language Processing, Project 4, Group 8.

We translate Northern Kurdish (Kurmanji, `kmr_Latn`) into Turkish (`tur_Latn`) with one multilingual model,
[`facebook/nllb-200-distilled-600M`](https://huggingface.co/facebook/nllb-200-distilled-600M), in two ways: **directly**,
and **through English**. Only the route changes; the model, the sentences and the decoding settings stay the same.

> **Status, 12 December 2026:** the test items and the evaluation rules are frozen. No translation has been produced yet.
> Results will be added here from the files in `results/`.

## Data

| Set | Use | Size | Source |
|---|---|---|---|
| NTREX-128 `kmr` / `tur` / `eng` | Main test set | 1,787 sentences, 110 news articles | [MicrosoftTranslator/NTREX](https://github.com/MicrosoftTranslator/NTREX), commit `468c6b6`, CC BY-SA 4.0 |
| NTREX-128, other articles | Development (output length, judge prompt) | 206 sentences, 13 articles | same |
| FLORES+ devtest | Second test set, automatic metrics only | 1,012 sentences | [openlanguagedata/flores_plus](https://huggingface.co/datasets/openlanguagedata/flores_plus), gated |

The raw NTREX files and the cleaned data are both in `data/`. FLORES+ text is not, because its card asks users not to
republish it; `scripts/fetch_flores.py` downloads it with your own access token, and the repository keeps sentence IDs and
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

The translations run on a GPU: open `notebooks/run_baselines.ipynb` in Google Colab and run it from top to bottom.

## What is in this repository

| Path | Content |
|---|---|
| `PROTOCOL.md` | Evaluation rules, fixed before the first translation |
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
| `scripts/calibrate.py` | Blind forms for people, Cohen's kappa |
| `notebooks/run_baselines.ipynb` | Colab notebook for all translation runs |
| `tests/` | Unit tests |
| `requirements.txt`, `requirements-translate.txt` | Pinned packages for scoring and for translation |
| `.gitattributes`, `.gitignore` | Line endings (raw files stay unchanged); files that are never committed |
| `LICENSE` | MIT licence for our code |

## Licences

Our code is under the MIT licence (`LICENSE`). Everything in `data/raw/ntrex/`, `data/clean/` and `data/frozen/` comes from
NTREX-128 and stays under CC BY-SA 4.0. The NLLB weights are published under CC BY-NC 4.0 and are not part of this
repository.
