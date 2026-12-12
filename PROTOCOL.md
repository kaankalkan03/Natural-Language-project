# Evaluation protocol, fixed before any translation was produced

Committed on 12 December 2026 together with the frozen test items. Nothing in this file was chosen after looking at a
system output. If something has to change later, the change and its reason are added at the end.

## Systems

Both routes use `facebook/nllb-200-distilled-600M` at revision `f8d333a098d19b4fd9a8b18f94170487ad3f821d`, in fp32,
beam search with 4 beams, no sampling.

- **Direct:** `kmr_Latn` → `tur_Latn`, one call.
- **English pivot:** `kmr_Latn` → `eng_Latn` (the English text is saved), then `eng_Latn` → `tur_Latn`.
- **Output length:** the course slides use `max_new_tokens=96`. NTREX has long news sentences, so the three calls are
  first run on the development items with 96. If any call is cut off on more than 1% of them, all calls use 256.

## Items

- Main test set: the 1,787 items (110 documents) in `data/frozen/test.ids`. Development items (13 other documents) are
  used for the output length, the judge prompt and the judge probes, and never for a reported score.
- Second test set: FLORES+ devtest, automatic metrics only.
- Of the 15 lines that were kept with a flag, 13 are test items. They stay in the main score; a second score without
  them is reported as well.
- The judge sees the first 300 items of `data/frozen/judge_order.ids`. People label the first 100 of these whose two
  translations differ, in the same order, so the first 40 are a valid smaller sample.
- If the two routes give the same text, the judge is not called. The item counts as a tie with `identical = true` and is
  left out of kappa.

## Automatic metrics

Corpus BLEU (sacreBLEU, `13a`) is the floor, and chrF++ is reported next to it. References and outputs go through the same
quotation-mark and white-space normalisation (`normalise` in `scripts/prepare_data.py`); raw outputs are stored.
Intervals: paired bootstrap over whole documents, 1,000 resamples, 95% percentile intervals, for each route and for the
difference direct − pivot.

## LLM judge

Every call is a new session without memory. System names are never shown. Answers: A, B, tie or review.

1. Round 1 shows the source and the two candidates in the mapped order.
2. Round 2 shows the same with A and B swapped.
3. Round 3 also shows the reference; its order comes from a separate salted draw.

Every answer is mapped back to direct, pivot, tie or review (c1, c2, c3).

- `judge_src` = c1 if c1 = c2, otherwise review.
- `position_flip`: c1 and c2 are both direct or pivot, and they differ.
- `conflict`: `judge_src` differs from c3. Every conflict is listed for bilingual review.
- `judge_final` = `judge_src` if there is no conflict, otherwise review.

The A/B mappings are made with secret salts. Only their SHA-256 values are committed before the judgments; the mappings
and salts are published after all judgments are recorded. The form for people has its own mapping and salt.

## People

- The primary number is Cohen's kappa between the bilingual reviewer and `judge_src`, on items that both decided. Also
  reported: kappa on all four answers, coverage, agreement on decided items, agreement on all items, the confusion
  matrix and a bootstrap interval.
- A person who reads Turkish but not Kurmanji can only compare the candidates with the Turkish reference and the English
  original. Such labels are reported separately as a monolingual check and never called bilingual calibration.
- No label comes from a language model, and nobody who has seen system outputs labels items.

## Changes

- 12 December 2026, before any translation was read or scored: the judge model. `claude-opus-5-5` and `claude-haiku-5-5` (both
  with effort `medium`) answer the same probes on development items. The model that fails fewer probes is used for all
  three rounds; with the same number of failures, it is `claude-opus-5-5`. If the chosen model fails more than 20% of the
  probes, the prompt is revised on development items and the probes are repeated. If the judge declines to answer, the
  item counts as review.
- 13 December 2026, after the LLM judge had finished and its results were known: Jev (TypeSafe AI) is added as a second
  judge. It sees the same 300 items in the same A/B order and the same three rounds, and the rounds are combined with the
  same rules. Jev returns a probability for A, B and tie; an answer below 0.67 counts as review. This limit is the example
  value of the TypeSafe documentation and was fixed before the first Jev answer. The LLM judge stays the main judge; Jev is
  reported separately, with Cohen's kappa between the two.
