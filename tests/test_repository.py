import json
import re
import subprocess
import unittest

from tests import ROOT


def tracked():
    # -z: names with other letters than ASCII are not quoted
    out = subprocess.run(["git", "ls-files", "-coz", "--exclude-standard"], cwd=ROOT, capture_output=True)
    return out.stdout.decode("utf-8").split("\0")[:-1]


class Repository(unittest.TestCase):
    def test_every_root_item_is_in_the_readme(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for item in {name.split("/")[0] for name in tracked()} - {"README.md"}:
            self.assertIn(f"`{item}", readme, item)

    def test_every_script_is_in_the_readme(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for path in [*ROOT.glob("scripts/*.py"), *ROOT.glob("notebooks/*.ipynb")]:
            self.assertIn(f"`{path.relative_to(ROOT).as_posix()}`", readme)

    def test_result_tables_are_up_to_date(self):
        import report
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(report.render(text), text)

    def test_counts_in_the_data_readme(self):
        text = (ROOT / "data" / "README.md").read_text(encoding="utf-8")
        made = json.loads((ROOT / "data" / "frozen" / "manifest.json").read_text(encoding="utf-8"))
        log = made["log_actions"]
        for part in (f"{made['lines_raw']:,} aligned lines", f"{made['lines_clean']:,} cleaned sentences",
                     f"{made['dev']['items']} development sentences ({made['dev']['documents']} articles)",
                     f"{made['test']['items']:,} test sentences ({made['test']['documents']} articles)",
                     f"touched {log['normalise']} fields", f"{log['drop']} removed", f"{log['repair']} typing",
                     f"{log['keep_flagged']} kept with a flag", f"{log['keep']} kept without one"):
            self.assertIn(part, text)

    def test_packages_are_pinned(self):
        for file in ROOT.glob("requirements*.txt"):
            for line in file.read_text(encoding="utf-8").splitlines():
                if line.strip() and not line.startswith("#"):
                    self.assertRegex(line, r"^[\w.-]+==[\w.]+$")

    def test_no_secret_cache_or_private_file(self):
        keys = re.compile(rb"hf_[A-Za-z0-9]{30,}|sk-ant-[A-Za-z0-9-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}")
        for name in tracked():
            self.assertNotRegex(name, r"__pycache__|\.pyc$|^private/|\.bin$|\.safetensors$")
            self.assertIsNone(keys.search((ROOT / name).read_bytes()), name)

    def test_notebooks_are_stored_without_output(self):
        for path in ROOT.glob("notebooks/*.ipynb"):
            for cell in json.loads(path.read_text(encoding="utf-8"))["cells"]:
                self.assertFalse(cell.get("outputs"), path.name)


if __name__ == "__main__":
    unittest.main()
