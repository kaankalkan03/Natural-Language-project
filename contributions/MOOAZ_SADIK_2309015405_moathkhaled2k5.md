# Mooaz Sadik

- Student ID: 2309015405
- GitHub username: `moathkhaled2k5`

## Responsibility area

Review of the README sections "Why these metrics" and "Limitations". The check was done with an AI assistant (Claude), and I
approved the findings below.

## Work done

- **14 December, README review.** I compared every number in "Limitations" with the tables in "Results" and
  `results/error_analysis.md`: the 27 Friday sentences, Jev sending about two thirds of the items to review (65.0% and 67.7%),
  the two judges choosing the same route where both decide (kappa 0.82 on 89 pairs), and the reverse direction having only
  BLEU and chrF++. All of them match. The reason for each metric is clear, and the claim that sentence chrF++ often disagrees
  with the judge is backed by section 3 of the error analysis (60 of 178 pairs).
- **Suggestions, not errors.** "Why these metrics" does not say what Jev is or why it is used as a second judge; "BLEU is the
  floor" is hard to understand; and the kappa bullet speaks of a choice between two routes, although the judges have four
  answers (direct, pivot, tie, review).
