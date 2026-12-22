from pathlib import Path
import shutil
import tempfile
import unittest

from validate import ROOT, reconcile

DATA = ROOT / "data"


class MigrationTests(unittest.TestCase):
    def test_equal_counts_do_not_hide_a_wrong_branch(self):
        report = reconcile(DATA / "legacy", DATA / "target_initial")
        placements = next(row for row in report["controls"] if row["entity"] == "placements")
        self.assertEqual((placements["legacy_rows"], placements["target_rows"]), (100, 100))
        self.assertEqual([(i["id"], i["code"]) for i in report["issues"]],
                         [("P-0042", "branch_mismatch")])
        self.assertEqual({b["decision"] for b in report["branches"]}, {"Hold"})

    def test_corrected_export_releases_both_branches(self):
        report = reconcile(DATA / "legacy", DATA / "target_corrected")
        self.assertEqual(report["issues"], [])
        self.assertEqual({b["decision"] for b in report["branches"]}, {"Ready"})

    def test_missing_candidate_creates_reference_and_key_exceptions(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target"
            shutil.copytree(DATA / "target_corrected", target)
            candidates = target / "candidates.csv"
            lines = candidates.read_text().splitlines()
            candidates.write_text("\n".join([lines[0], *lines[2:]]) + "\n")
            report = reconcile(DATA / "legacy", target)
            self.assertIn(("P-0001", "missing_candidate_reference"),
                          {(i["id"], i["code"]) for i in report["issues"]})
            self.assertIn(("C-0001", "missing_target_record"),
                          {(i["id"], i["code"]) for i in report["issues"]})

    def test_duplicate_key_stops_ambiguous_join(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target"
            shutil.copytree(DATA / "target_corrected", target)
            placements = target / "placements.csv"
            content = placements.read_text()
            placements.write_text(content + content.splitlines()[1] + "\n")
            with self.assertRaisesRegex(ValueError, "duplicate ID P-0001"):
                reconcile(DATA / "legacy", target)


if __name__ == "__main__":
    unittest.main()
