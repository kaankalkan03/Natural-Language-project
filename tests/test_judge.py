import csv
import itertools
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import tests  # noqa: F401  (puts scripts/ on the path)

import blinding
import calibrate
import judge as j
from common import read_jsonl, write_jsonl


class Mapping(unittest.TestCase):
    items = [f"i{n}" for n in range(200)]

    def test_round_two_swaps_round_one(self):
        mapping = blinding.make_mapping("judge", self.items, "salt")
        for item in self.items:
            self.assertEqual(blinding.sides(mapping, item, 2), blinding.sides(mapping, item, 1)[::-1])

    def test_round_three_and_the_forms_have_their_own_order(self):
        judge = blinding.make_mapping("judge", self.items, "salt")
        form = blinding.make_mapping("bilingual_form", self.items, "other salt")
        self.assertNotEqual(judge["direct_is_A"], judge["direct_is_A_round3"])
        self.assertNotEqual(judge["direct_is_A"], form["direct_is_A"])
        self.assertTrue(70 < sum(judge["direct_is_A"].values()) < 130)

    def test_canonical(self):
        shown = ("pivot", "direct")
        self.assertEqual([blinding.canonical(v, shown) for v in j.VERDICTS], ["pivot", "direct", "tie", "review"])

    def test_changed_mapping_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.multiple(blinding, PRIVATE=Path(folder), PUBLISHED=Path(folder) / "eval",
                                    HASHES=Path(folder) / "eval" / "h.json"):
            blinding.create()
            blinding.load("judge")
            with self.assertRaises(SystemExit):
                blinding.create()
            path = Path(folder) / "mapping_judge.json"
            path.write_text(path.read_text().replace("true", "false", 1))
            with self.assertRaises(SystemExit):
                blinding.load("judge")


class Rounds(unittest.TestCase):
    def test_rules_for_every_combination(self):
        for c1, c2, c3 in itertools.product(j.ANSWERS, repeat=3):
            row = j.consolidate(c1, c2, c3)
            self.assertEqual(row["judge_src"], c1 if c1 == c2 else "review")
            self.assertEqual(row["position_flip"], {c1, c2} == {"direct", "pivot"})
            self.assertEqual(row["conflict"], row["judge_src"] != c3)
            self.assertEqual(row["judge_final"], c1 if c1 == c2 == c3 else "review")

    def test_sign_test_by_hand(self):
        self.assertAlmostEqual(j.sign_test(5, 0), 2 / 32)
        self.assertEqual(j.sign_test(3, 3), 1.0)

    def test_shares(self):
        rows = [{"doc_id": str(n), "x": "direct" if n < 30 else "pivot"} for n in range(40)]
        result = j.shares(rows, "x", resamples=200)
        self.assertEqual(result["direct"]["share"], 0.75)
        self.assertGreater(result["direct_minus_pivot"]["interval"][0], 0)


class Prompt(unittest.TestCase):
    def test_no_route_name_and_reference_only_in_round_three(self):
        for reference in (None, "referans"):
            system, message = j.build_prompt("kaynak", "bir", "iki", reference)
            for word in ("direct", "pivot", "nllb", "english route"):
                self.assertNotIn(word, (system + message).lower())
            self.assertEqual("<reference>" in message, reference is not None)

    def test_change_number(self):
        self.assertEqual(j.change_number("saat 12'de 3 kişi"), "saat 15'de 3 kişi")
        self.assertIsNone(j.change_number("sayı yok"))


    def test_prompt_version_depends_on_the_model(self):
        self.assertEqual(j.prompt_version(), j.prompt_version(j.MODEL))
        self.assertEqual(len({j.prompt_version(model) for model in j.CANDIDATES}), len(j.CANDIDATES))


class Kappa(unittest.TestCase):
    def test_two_by_two_by_hand(self):
        # observed 0.7; expected 0.5 * 0.6 + 0.5 * 0.4 = 0.5; kappa 0.4
        pairs = [("a", "a")] * 20 + [("a", "b")] * 5 + [("b", "a")] * 10 + [("b", "b")] * 15
        self.assertAlmostEqual(calibrate.kappa(pairs), 0.4)

    def test_three_classes_by_hand(self):
        # observed 4/6; expected (2*2 + 2*3 + 2*1) / 36 = 1/3; kappa 0.5
        pairs = [("a", "a"), ("a", "b"), ("b", "b"), ("b", "b"), ("c", "c"), ("c", "a")]
        self.assertAlmostEqual(calibrate.kappa(pairs), 0.5)

    def test_undefined(self):
        self.assertIsNone(calibrate.kappa([("a", "a")] * 5))
        self.assertIsNone(calibrate.kappa([]))


class WholeChain(unittest.TestCase):
    """A judge that always finds the direct translation, and a person who agrees, must give kappa 1."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        patches = [
            mock.patch.multiple(blinding, PRIVATE=self.root / "private", PUBLISHED=self.root / "eval",
                                HASHES=self.root / "eval" / "mapping_sha256.json"),
            mock.patch.multiple(j, RESULTS=self.root / "results", FOLDER=self.root / "results" / "judge"),
            mock.patch.multiple(calibrate, RESULTS=self.root / "results", EVAL=self.root / "eval"),
            mock.patch.object(j, "ClaudeJudge", lambda model=j.MODEL: self.fake_judge), mock.patch("builtins.print")]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        from translate import load_set
        lines = [{"item_id": row["item_id"], "direct": f"good {n}" if n % 10 else "same",
                  "pivot_en": "", "pivot": f"{'good' if n % 3 == 1 else 'bad'} {n}b" if n % 10 else "same", "cut": {}}
                 for n, row in enumerate(load_set("ntrex_test"))]
        write_jsonl(self.root / "results" / "predictions" / "ntrex_test_kmr-tur.jsonl", lines)

    @staticmethod
    def choose(a, b):
        good = a.startswith("good"), b.startswith("good")
        if all(good):  # both good: prefer the one without the b at the end
            return "B" if a.endswith("b") else "A"
        return "A" if good[0] else "B"

    def fake_judge(self, system, message):
        a, b = (message.split(f"<translation_{side}>\n")[1].split("\n</")[0] for side in "AB")
        return {"units": [], "reason": "", "verdict": self.choose(a, b)}, {"model": "fake"}

    def test_chain(self):
        blinding.create()
        for n in (1, 2, 3):
            j.command_run(n)
        j.command_consolidate()
        summary = json.loads((self.root / "results/judge/summary.json").read_text())
        identical = summary["identical"]
        self.assertGreater(identical, 0)
        self.assertEqual(summary["judge_src"]["counts"]["direct"], 300 - identical)
        self.assertEqual((summary["position_flip_share"], summary["conflict_share"]), (0, 0))

        calibrate.command_forms()
        for kind in ("bilingual", "turkish"):
            with open(self.root / f"eval/form_{kind}.csv", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 100)
            self.assertFalse({"direct", "pivot"} & set(" ".join(rows[0]).split()))
            for n, row in enumerate(rows):
                row["answer"] = self.choose(row["A"], row["B"]) if n < 40 else ""
            path = self.root / "eval/labels" / f"{kind}_test.csv"
            path.parent.mkdir(exist_ok=True)
            with open(path, "w", encoding="utf-8-sig", newline="") as file:
                writer = csv.DictWriter(file, rows[0])
                writer.writeheader()
                writer.writerows(rows)
        calibrate.command_kappa()
        result = json.loads((self.root / "results/calibration.json").read_text())
        self.assertEqual(result["judge"]["bilingual_test"]["items"], 40)
        self.assertEqual(result["judge"]["bilingual_test"]["agreement_all"], 1.0)
        self.assertEqual(result["between_people"]["bilingual_test / turkish_test"]["agreement_all"], 1.0)

    def test_a_stopped_run_continues(self):
        blinding.create()
        j.command_run(1)
        path = self.root / "results/judge/round1.jsonl"
        rows = read_jsonl(path)
        write_jsonl(path, rows[:50])
        j.command_run(1)
        self.assertEqual([r["item_id"] for r in read_jsonl(path)], [r["item_id"] for r in rows])


class Probes(unittest.TestCase):
    def test_probes_use_development_items_and_a_good_judge_passes(self):
        from translate import load_set
        rows = load_set("ntrex_dev")
        lines = [{"item_id": r["item_id"], "direct": "x", "pivot": "y", "cut": {"direct": False}} for r in rows]
        probes = j.build_probes(rows, lines)
        kinds = [kind for _, kind, *_ in probes]
        self.assertEqual({k: kinds.count(k) for k in set(kinds)},
                         {"wrong_number": 10, "wrong_reference": 10, "identical": 5, "order_1": 10, "order_2": 10})
        answers = [{"item_id": f"{i}/{kind}", "verdict": "A" if kind == "order_1" else "B" if kind == "order_2"
                    else accepted[0]} for i, kind, *_, accepted in probes]
        self.assertEqual(j.score_probes(probes, answers)["failed_share"], 0)


if __name__ == "__main__":
    unittest.main()
