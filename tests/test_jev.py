import unittest
from unittest import mock

import tests  # noqa: F401  (puts scripts/ on the path)

import jev


def response(a, b, tie, choice):
    return {"model": "jev-1.14.0", "usage": {"input_tokens": 10, "output_tokens": 2}, "answers": {
        "better": {"type": "choice", "choice": choice, "confidence": 0.5, "probabilities": {"A": a, "B": b, "tie": tie}}}}


class Answers(unittest.TestCase):
    def test_low_probability_is_review(self):
        self.assertEqual(jev.read_answer(response(0.70, 0.2, 0.1, "A"))[0]["verdict"], "A")
        self.assertEqual(jev.read_answer(response(0.67, 0.2, 0.13, "A"))[0]["verdict"], "A")
        low = jev.read_answer(response(0.66, 0.3, 0.04, "A"))[0]
        self.assertEqual((low["verdict"], low["choice"]), ("review", "A"))

    def test_unknown_option_stops(self):
        with self.assertRaises(ValueError):
            jev.read_answer(response(0.9, 0.1, 0.0, "C"))


class Request(unittest.TestCase):
    def test_no_route_name_and_reference_only_when_given(self):
        for reference in (None, "referans"):
            state, question = jev.build_request("kaynak", "bir", "iki", reference)
            text = str(state) + str(question)
            for word in ("direct", "pivot", "nllb"):
                self.assertNotIn(word, text.lower())
            self.assertEqual("reference_turkish" in state, reference is not None)

    def test_key_is_required(self):
        with mock.patch.dict("os.environ", {}, clear=True), self.assertRaises(SystemExit):
            jev.Jev()


if __name__ == "__main__":
    unittest.main()
