import json
import unittest

from tests import ROOT

import prepare_data as p
from common import read_ids, read_jsonl, sha256_file, stable_order


def row(kmr, tur="bir cümle burada", eng="a sentence here", item="x-1", doc="d1"):
    return {"item_id": item, "doc_id": doc, "kmr": kmr, "tur": tur, "eng": eng}


class Normalise(unittest.TestCase):
    def test_quotes_and_apostrophes(self):
        self.assertEqual(p.normalise("Welsh’ê ``baş`` e"), "Welsh'ê \"baş\" e")
        self.assertEqual(p.normalise("Ross`ê ‘‘Tir’’ “na”"), "Ross'ê \"Tir\" \"na\"")

    def test_spaces(self):
        self.assertEqual(p.normalise(" sibehê .\u00a0\u00a0Dr. Pawpaw :\r"), "sibehê. Dr. Pawpaw:")

    def test_decomposed_letters_are_composed(self):
        self.assertEqual(p.normalise("e\u0302"), "ê")

    def test_words_are_untouched(self):
        text = "Ez hatim û çûm, 2.8 milyar; .5 ma?"
        self.assertEqual(p.normalise(text), text)


class Flags(unittest.TestCase):
    def test_thousands_separators(self):
        self.assertEqual(p.numbers("25.000 kişi, 7,1 ve 1,234"), {"25000", "7", "1", "1234"})

    def test_number_missing(self):
        found = p.flags(row("Li wir sekinîn û man", "48 saat orada kaldı", "stayed for 48 hours"))
        self.assertIn("number_missing_in_kmr", found)

    def test_digit_inside_word(self):
        self.assertIn("digit_inside_word", p.flags(row("Rikeberiy7a hilbijartinê")))
        self.assertNotIn("digit_inside_word", p.flags(row("Di 2017an de bû")))

    def test_clean_line_has_no_flag(self):
        self.assertEqual(p.flags(row("Ev hevokek e li vir")), [])


class Clean(unittest.TestCase):
    def decision(self, action, old="", new=""):
        return {"x-1": {"item_id": "x-1", "action": action, "old": old, "new": new, "reason": "r"}}

    def test_flagged_line_without_decision_stops(self):
        with self.assertRaises(SystemExit):
            p.clean([row("Rikeberiy7a hilbijartinê")], {})

    def test_repair_and_drop(self):
        raw = [row("Rikeberiy7a hilbijartinê")]
        rows, log = p.clean(raw, self.decision("repair", "y7a", "ya"))
        self.assertEqual(rows[0]["kmr"], "Rikeberiya hilbijartinê")
        self.assertEqual(log[-1]["action"], "repair")
        rows, log = p.clean(raw, self.decision("drop"))
        self.assertEqual((rows, log[-1]["action"]), ([], "drop"))

    def test_duplicate_needs_a_decision(self):
        with self.assertRaises(SystemExit):
            p.clean([row("Ev hevokek e", item="x-0"), row("Ev hevokek e")], {})


class Split(unittest.TestCase):
    def test_documents_never_cross(self):
        rows = [row("a", item=f"i{n}", doc=f"d{n % 40}") for n in range(400)]
        dev, test, order = p.split(rows)
        doc = {r["item_id"]: r["doc_id"] for r in rows}
        self.assertFalse({doc[i] for i in dev} & {doc[i] for i in test})
        self.assertEqual(sorted(order), sorted(test))
        self.assertEqual(p.split(rows[::-1])[2], order)

    def test_order_depends_on_the_salt_only(self):
        self.assertEqual(stable_order("abc", "s"), stable_order("cba", "s"))


class FrozenFiles(unittest.TestCase):
    """The committed data are exactly what the committed code produces."""

    def test_manifest_and_rebuild(self):
        manifest = json.loads((ROOT / "data/frozen/manifest.json").read_text(encoding="utf-8"))
        for name, expected in manifest["sha256"].items():
            self.assertEqual(sha256_file(ROOT / name), expected, name)
        rows, log = p.clean(p.load_raw(), p.load_decisions())
        self.assertEqual(rows, read_jsonl(ROOT / "data/clean/ntrex.jsonl"))
        self.assertEqual(log, read_jsonl(ROOT / "data/cleaning_log.jsonl"))
        for name, ids in zip(("dev", "test", "judge_order"), p.split(rows)):
            self.assertEqual(ids, read_ids(ROOT / f"data/frozen/{name}.ids"))


if __name__ == "__main__":
    unittest.main()
