# Berkay Hakan Sadi

- Student ID: 2309011065
- GitHub username: `hakanstarlord`

## Responsibility area

Language pair, data, both translation routes, scoring, the two judges, error analysis, README and presentation. The code and the
texts were written with an AI assistant (Claude); I made the decisions below, ran the model and approved every push.

## Work done

- **12 December, language pair.** We first planned Darija → French but found no reader for it, so I changed the pair to
  Kurmanji → Turkish.
- **12 December, data.** Frozen NTREX-128 test set: raw and clean files, one decision for each of the 40 flagged lines, split by
  article, SHA-256 values. Committed before the first translation.
  Files: `scripts/prepare_data.py`, `data/`, `PROTOCOL.md`.
- **12 December, translations.** Ran `notebooks/run_baselines.ipynb` on Google Colab: direct route and English pivot, both
  directions on NTREX-128, and FLORES+.
  Files: `scripts/translate.py`, `results/predictions/`, `results/runs/`.
- **12–13 December, evaluation.** BLEU and chrF++ with intervals, three rounds with Claude Opus 5.5 on 300 items, and Jev as a
  second judge with a limit that was fixed before its first answer.
  Files: `scripts/score.py`, `judge.py`, `jev.py`, `calibrate.py`, `report.py`, `results/metrics/`, `judge/`, `jev/`.
- **14 December, error analysis and texts.** Weekday, number and meaning-unit tables, examples, README and the slides.
  Files: `scripts/error_analysis.py`, `results/error_analysis.md`, `README.md`, `data/README.md`.

## Not done

The bilingual calibration is missing, because nobody who reads Kurmanji has labelled the items.
