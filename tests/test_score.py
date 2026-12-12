import importlib.util
import math
import unittest

import tests  # noqa: F401  (puts scripts/ on the path)

if importlib.util.find_spec("sacrebleu") is None:
    raise unittest.SkipTest("sacrebleu is not installed (pip install -r requirements.txt)")

import sacrebleu

import score as s


def data(direct, pivot, references, documents):
    rows = [{"item_id": str(n), "doc_id": d, "kmr": f"çavkanî {n}", "tur": r, "eng": "e", "flags": []}
            for n, (r, d) in enumerate(zip(references, documents))]
    cut = {"direct": False, "pivot_step1": False, "pivot_step2": False}
    predictions = [{"item_id": str(n), "direct": a, "pivot_en": "e", "pivot": b, "cut": cut}
                   for n, (a, b) in enumerate(zip(direct, pivot))]
    return rows, predictions


REFERENCES = ["bu akşam eve erken gidiyorum dedi", "yarın sabah okulda toplantı var", "kitap masanın üstünde duruyor şimdi"]
CLOSE = ["bu akşam eve erken gidiyorum", "yarın sabah okulda bir toplantı var", "kitap masanın üstünde duruyor"]
FAR = ["akşam eve git", "sabah okul toplantı", "kitap masa"]


class Scores(unittest.TestCase):
    def test_bleu_by_hand(self):
        # 5 of 5 words, all n-grams correct, reference 6 words: BLEU = 100 * exp(1 - 6/5)
        metric = s.metrics()["bleu"]
        counts = s.statistics(metric, ["a b c d e"], ["a b c d e f"])
        self.assertAlmostEqual(s.corpus_score(metric, counts), 100 * math.exp(1 - 6 / 5), places=6)

    def test_same_as_the_public_sacrebleu_functions(self):
        rows, predictions = data(CLOSE, FAR, REFERENCES, "abc")
        scores = s.evaluate(rows, predictions, "kmr", "tur", resamples=20)["scores"]
        self.assertEqual(scores["bleu"]["direct"]["score"],
                         round(sacrebleu.corpus_bleu(CLOSE, [REFERENCES]).score, 2))
        self.assertEqual(scores["chrf++"]["pivot"]["score"],
                         round(sacrebleu.corpus_chrf(FAR, [REFERENCES], word_order=2).score, 2))

    def test_difference_and_determinism(self):
        rows, predictions = data(CLOSE, FAR, REFERENCES, "abc")
        one, two = (s.evaluate(rows, predictions, "kmr", "tur", resamples=50) for _ in range(2))
        self.assertEqual(one, two)
        self.assertGreater(one["scores"]["chrf++"]["difference"]["interval"][0], 0)

    def test_equal_routes_have_no_difference(self):
        rows, predictions = data(CLOSE, CLOSE, REFERENCES, "aab")
        result = s.evaluate(rows, predictions, "kmr", "tur", resamples=20)
        self.assertEqual(result["scores"]["bleu"]["difference"], {"score": 0.0, "interval": [0.0, 0.0]})
        self.assertEqual(result["identical_outputs"], 3)

    def test_wrong_items_stop(self):
        rows, predictions = data(CLOSE, FAR, REFERENCES, "abc")
        with self.assertRaises(SystemExit):
            s.evaluate(rows, predictions[::-1], "kmr", "tur")


if __name__ == "__main__":
    unittest.main()
