import unittest

import tests  # noqa: F401  (puts scripts/ on the path)

import translate as t
from common import sha256_text
from fetch_flores import join


class FakeModel:
    """Marks each text with the route it took, and cuts texts longer than 20 letters."""

    def __init__(self):
        self.calls = []

    def __call__(self, texts, source, target):
        self.calls.append((source, target))
        return [(f"{text}>{target[:3]}", len(text) > 20) for text in texts]


class Routes(unittest.TestCase):
    rows = [{"item_id": "1", "kmr": "ev", "tur": "bu"}, {"item_id": "2", "kmr": "ev " * 9, "tur": "bu"}]

    def test_pivot_uses_the_saved_english_text(self):
        model = FakeModel()
        out = t.translate_set(self.rows, "kmr", "tur", model)
        self.assertEqual(model.calls, [("kmr_Latn", "tur_Latn"), ("kmr_Latn", "eng_Latn"), ("eng_Latn", "tur_Latn")])
        self.assertEqual(out[0]["direct"], "ev>tur")
        self.assertEqual(out[0]["pivot"], out[0]["pivot_en"] + ">tur")
        self.assertEqual([r["item_id"] for r in out], ["1", "2"])
        self.assertEqual(out[1]["cut"], {"direct": True, "pivot_step1": True, "pivot_step2": True})

    def test_reverse(self):
        out = t.translate_set(self.rows, "tur", "kmr", FakeModel())
        self.assertEqual((out[0]["direct"], out[0]["pivot_en"]), ("bu>kmr", "bu>eng"))


class Length(unittest.TestCase):
    def test_was_cut_ignores_the_start_token(self):
        self.assertTrue(t.was_cut([2, 256184, 5, 6], eos=2))
        self.assertFalse(t.was_cut([2, 256184, 5, 2, 1], eos=2))

    def test_rule(self):
        self.assertEqual(t.choose_length({"a": 0.01, "b": 0.0}), 96)
        self.assertEqual(t.choose_length({"a": 0.0, "b": 0.011}), 256)


class Sets(unittest.TestCase):
    def test_sizes_and_order(self):
        test = t.load_set("ntrex_test")
        self.assertEqual((len(test), len(t.load_set("ntrex_dev"))), (1787, 206))
        self.assertEqual(test[0].keys() >= {"item_id", "doc_id", "kmr", "tur", "eng", "flags"}, True)


class Flores(unittest.TestCase):
    def files(self):
        return {key: {7: {"id": 7, "text": f"{key} text", "url": "u", "domain": "d", "topic": "t"}}
                for key in ("kmr", "tur", "eng")}

    def test_index_has_no_text(self):
        text, index = join(self.files())
        self.assertEqual(text[0]["kmr"], "kmr text")
        self.assertNotIn("text", str(index))
        self.assertEqual(index[0]["sha256_kmr"], sha256_text("kmr text"))

    def test_different_ids_stop(self):
        files = self.files()
        files["tur"] = {8: files["tur"][7]}
        with self.assertRaises(SystemExit):
            join(files)


if __name__ == "__main__":
    unittest.main()
