import importlib.util
import json
import unittest

import tests  # noqa: F401  (puts scripts/ on the path)
import error_analysis as e


class Rules(unittest.TestCase):
    def test_weekday_names(self):
        self.assertEqual(e.days_in("Di roja Îniyê de", 0), {"Friday"})
        self.assertEqual(e.days_in("roja înê û şeva şemiyê", 0), {"Friday", "Saturday"})
        self.assertEqual(e.days_in("ew hêvîdar in û li malê ne", 0), set())  # "in" is a verb ending, not Friday
        self.assertEqual(e.days_in("roja pêncşemê, ne yekşem", 0), {"Thursday", "Sunday"})
        self.assertEqual(e.days_in("Cumartesi ve pazartesi", 1), {"Saturday", "Monday"})
        self.assertEqual(e.days_in("CUMA günü, Pazar'a kadar", 1), {"Friday", "Sunday"})
        self.assertEqual(e.days_in("on Friday night", 2), {"Friday"})

    def test_weekday_table_counts_only_clear_sentences(self):
        rows = [{"item_id": "1", "kmr": "roja înê", "tur": "cuma günü", "eng": "on Friday"},
                {"item_id": "2", "kmr": "roja înê", "tur": "cuma günü", "eng": "Friday"},
                {"item_id": "3", "kmr": "roja înê", "tur": "dün", "eng": "Friday"}]
        lines = {"1": {"direct": "cuma", "pivot_en": "Monday", "pivot": "pazartesi"},
                 "2": {"direct": "bugün", "pivot_en": "Friday", "pivot": "cuma"}, "3": {}}
        friday = e.weekdays(rows, lines)["Friday"]
        self.assertEqual(friday["items"], 2)
        self.assertEqual(friday["right"], {"direct": 1, "pivot_en": 1, "pivot": 1})
        self.assertEqual(friday["outcome"]["direct"], {"right": 1, "another day": 0, "no weekday": 1})
        self.assertEqual(friday["outcome"]["pivot"], {"right": 1, "another day": 1, "no weekday": 0})

    def test_wilson_interval(self):
        self.assertEqual(e.wilson(0, 10), [0.0, 0.278])
        self.assertEqual(e.wilson(5, 10), [0.237, 0.763])
        self.assertIsNone(e.wilson(0, 0))

    def test_repeated_text(self):
        self.assertTrue(e.repeats("a b a b a b a b"))
        self.assertTrue(e.repeats("x yağmurlu yağmurlu yağmurlu yağmurlu"))
        self.assertFalse(e.repeats("a b a b a b a c"))

    def test_numbers(self):
        self.assertEqual(dict(e.numbers("26,750 û 3.5 û 7")), {"26.750": 1, "3.5": 1, "7": 1})


class Files(unittest.TestCase):
    @unittest.skipIf(importlib.util.find_spec("sacrebleu") is None, "sacrebleu is not installed")
    def test_tables_are_up_to_date(self):
        rows, lines, data = e.analyse()
        self.assertEqual(json.loads(e.JSON.read_text(encoding="utf-8")), json.loads(json.dumps(data)))
        self.assertEqual(e.TABLES.read_text(encoding="utf-8"), e.render(rows, lines, data))

    def test_examples_are_judged_items(self):
        judged = set(e.blinding.judge_items())
        self.assertTrue(all(item in judged for item, _, _ in e.EXAMPLES))


if __name__ == "__main__":
    unittest.main()
