# Data

Two test sets for Kurmanji (Northern Kurdish, Latin script) and Turkish. Nothing here is training data: we train no model.

## Sources and licences

| Set | Source | Licence and access |
|---|---|---|
| NTREX-128 | [MicrosoftTranslator/NTREX](https://github.com/MicrosoftTranslator/NTREX), commit `468c6b69c7f6a75d31d4743d9daba2af566cc18d`, downloaded on 12 December 2026 | CC BY-SA 4.0 (`raw/ntrex/LICENSE.md`). Raw files, cleaned files and everything derived from them keep this licence |
| FLORES+ devtest | [openlanguagedata/flores_plus](https://huggingface.co/datasets/openlanguagedata/flores_plus), revision `286d1e920e5ad8cf3a5bbbb5baac111d13d082de` | Gated: accept the terms on Hugging Face, then run `HF_TOKEN=... python scripts/fetch_flores.py`. The card asks users not to republish the text, so only IDs, article addresses and SHA-256 values are here |

NTREX-128 is an English news test set (WMT 2019) that professional translators put into other languages. The Kurmanji and the
Turkish text are therefore both translations from English.

## Files

| File | Content |
|---|---|
| `raw/ntrex/newstest2019-ref.kmr.txt`, `newstest2019-ref.tur.txt`, `newstest2019-src.eng.txt` | The published files, byte for byte: 1,997 aligned lines each |
| `raw/ntrex/DOCUMENT_IDS.tsv` | The article of each line |
| `raw/ntrex/SOURCE.json` | Commit, date and SHA-256 values |
| `clean/ntrex.jsonl` | 1,993 cleaned sentences: `item_id` (`ntrex-` and the line number), `doc_id` (article), `kmr`, `tur`, `eng`, `flags` |
| `cleaning_decisions.tsv` | One decision with a reason for each of the 40 flagged lines |
| `cleaning_log.jsonl` | Every change: line, field, text before and after |
| `frozen/dev.ids`, `frozen/test.ids` | 206 development sentences (13 articles) and 1,787 test sentences (110 articles) |
| `frozen/judge_order.ids` | The test sentences in the fixed order for the judge and the forms |
| `frozen/manifest.json` | Seed, counts and SHA-256 values, committed before the first translation |
| `flores_plus/devtest_index.jsonl` | 1,012 rows: ID, article address, domain, topic and one SHA-256 value per language |

## Cleaning

`scripts/prepare_data.py` turns the raw files into the clean ones. It looks only at the Kurmanji, Turkish and English text,
never at a system output.

1. **Rules for every line:** Unicode NFC, control characters, spaces, and one form for quotation marks and apostrophes (the
   Kurmanji file mixes seven characters). Words are never changed. This touched 606 fields.
2. **Flags:** lines whose numbers, length or content do not fit the other two languages, exact duplicates, and Kurmanji lines
   that copy the English. 40 lines were flagged.
3. **Decisions, line by line:** 4 removed (a misaligned pair, a mostly untranslated line, a duplicate, a French sentence), 2 typing
   errors repaired, 15 kept with a flag, 19 kept without one. The decisions were drafted with an AI assistant; where the
   intended Kurmanji word was not certain, the text was left as it is.
4. **Split by article,** with a fixed seed, so no article is in both development and test.

Run `python scripts/prepare_data.py` to rebuild all files; `python -m unittest` compares the result with the frozen version.
