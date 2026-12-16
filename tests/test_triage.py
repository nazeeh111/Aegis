import json
import unittest
from copy import deepcopy
from pathlib import Path

from aegis.engine import analyze
from aegis.evidence import Invalid, read, validate
from benchmark.score import aegis, run

ROOT = Path(__file__).parents[1]


class TriageTests(unittest.TestCase):
    def setUp(self):
        self.data = read(ROOT / "fixtures/harbor.json")
        self.codec = "node_modules/bay-codec"

    def group(self, key):
        validate(self.data)
        return next(g for g in analyze(self.data)["groups"] if g["id"] == key)

    def row(self, key, asset):
        return next(r for r in self.group(key)["assets"] if r["asset"] == asset)

    def latest(self, asset):
        return max(
            (r for r in self.data["observations"] if r["asset"] == asset), key=lambda r: r["at"]
        )

    def test_version_only_is_not_presence(self):
        row = self.row("D8", "east")
        self.assertTrue(row["history"][-1]["matches"])
        self.assertIsNone(row["history"][-1]["present"])
        self.assertTrue(row["needs_evidence"])
        self.assertEqual(self.row("D8", "lab")["state"], "unaffected")
        self.assertFalse(self.row("L10", "east")["history"][-1]["matches"])
        self.assertNotIn("diff", self.group("L10")["change"])

    def test_proposed_and_merged_are_not_deployment(self):
        self.assertIsNone(self.group("R9")["change"]["merged"])
        self.assertEqual(self.row("R9", "east")["state"], "open")
        self.assertEqual(self.group("C5")["change"]["merged"], self.data["head"])
        self.assertEqual(self.row("C5", "east")["state"], "open")
        self.assertEqual(self.row("C5", "north")["state"], "closed")
        self.assertEqual(self.row("C5", "west")["state"], "reopened")

    def test_independent_of_input_order(self):
        original = analyze(self.data)
        self.data["observations"].reverse()
        self.assertEqual(analyze(self.data), original)

    def test_missing_evidence_never_closes(self):
        self.assertEqual(self.row("C5", "edge")["state"], "stale")
        self.assertEqual(self.row("R9", "vault")["state"], "inaccessible")
        self.assertEqual(self.row("R9", "canary")["state"], "missing observation")
        obs = self.latest("north")
        obs["facts"].clear()
        self.assertTrue(self.row("C5", "north")["needs_evidence"])
        obs["facts"][self.codec] = {"value": "1.0.0"}
        self.assertEqual(self.row("C5", "north")["state"], "conflicting values")
        obs["digest"] = "sha256:" + "a" * 64
        self.assertEqual(self.row("C5", "north")["state"], "unlinked artifact")
        self.data["assets"]["north"]["access"] = "denied"
        self.assertEqual(self.row("C5", "north")["state"], "inaccessible")

    def test_cutoff_boundary_and_roll_forward(self):
        self.latest("north")["at"] = "2026-01-13T12:00:00Z"
        self.assertEqual(self.row("C5", "north")["state"], "closed")
        self.data["as_of"] = "2026-01-15T12:00:01Z"
        self.assertEqual(self.row("C5", "north")["state"], "stale")
        self.data["as_of"] = "2026-03-01T12:00:00Z"
        self.assertIsNone(analyze(self.data)["first"])

    def test_diff_requires_verified_merge_and_artifact(self):
        self.data["proposals"]["R9"]["merged"] = self.data["head"]
        with self.assertRaises(Invalid):
            validate(self.data)
        del self.data["proposals"]["R9"]["merged"]
        self.data["snapshots"][self.data["head"]]["package-lock.json"]["name"] = "edited"
        with self.assertRaises(Invalid):
            validate(self.data)

    def test_reject_future_and_ambiguous(self):
        sample = deepcopy(self.latest("east"))
        self.data["observations"].append(sample)
        with self.assertRaises(Invalid):
            validate(self.data)
        sample["at"] = "2026-01-16T09:00:00Z"
        with self.assertRaises(Invalid):
            validate(self.data)

    def test_absence_is_explicit(self):
        self.latest("west")["facts"][self.codec] = {"absent": True}
        self.assertEqual(self.row("C5", "west")["state"], "closed")
        self.latest("west")["facts"][self.codec]["value"] = "1.0.0"
        with self.assertRaises(Invalid):
            validate(self.data)

    def test_duplicate_reports_do_not_increase_coverage(self):
        original = self.group("C5")
        extra = dict(self.data["reports"][0], id="extra")
        self.data["reports"].append(extra)
        self.assertIn("extra", self.group("C5")["reports"])
        self.assertEqual(original["score"], self.group("C5")["score"])
        extra["revision"] = self.data["head"]
        self.assertNotIn("extra", self.group("C5")["reports"])
        extra["revision"] = self.data["reports"][0]["revision"]
        extra["target"] = "bucket.archive"
        self.assertNotIn("extra", self.group("C5")["reports"])
        self.assertNotEqual(self.group("A7")["reports"], self.group("M7")["reports"])

    def test_treatment_is_not_clearance(self):
        self.assertTrue(self.row("M7", "warehouse")["repair"])
        self.assertTrue(self.row("R9", "island")["affected"])
        self.assertFalse(self.row("R9", "island")["repair"])
        decision = self.data["decisions"][1]
        original = decision["digest"]
        decision["digest"] = self.latest("east")["digest"]
        self.assertTrue(self.row("R9", "island")["repair"])
        decision.update(digest=original, until=self.data["as_of"])
        self.assertTrue(self.row("R9", "island")["repair"])

    def test_priority_changes_with_evidence(self):
        self.assertEqual(self.group("C5")["coverage"], 3)
        self.assertEqual(self.group("C5")["score"], 13)
        self.assertEqual(self.group("R9")["score"], 9)
        self.assertEqual(self.row("M7", "warehouse")["points"], 2.1)
        note = next(n for n in self.group("R9")["sensitivity"] if n["asset"] == "canary")
        self.latest("canary")["facts"]["node_modules/ink-render"] = {
            "value": "2.0.0",
            "exposed": True,
        }
        self.assertEqual(self.group("R9")["rank"], note["rank"])
        self.assertEqual(self.group("R9")["score"], note["score"])
        self.assertEqual(analyze(self.data)["first"], "R9")

    def test_labeled_outcomes(self):
        labels = json.loads((ROOT / "benchmark/labels.json").read_text())
        for fixture, truth in labels.items():
            result = aegis(read(ROOT / f"fixtures/{fixture}.json"))
            for field, expected in truth.items():
                self.assertEqual(
                    result[field], set(expected) if isinstance(expected, list) else expected
                )

    def test_scorecard(self):
        result = run()
        for fixture, errors in [("harbor", [2, 7, 4]), ("relay", [2, 9, 4])]:
            for method, row in result[fixture].items():
                counts = [len(row[k]) for k in ("missed", "unnecessary", "false_closures")]
                self.assertEqual(counts, errors if method == "raw" else [0, 0, 0])
