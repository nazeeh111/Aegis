"""Published tour, export contracts and comparison edge cases."""

import base64
import hashlib
import re
import tempfile
import unittest
from pathlib import Path

from aegis.__main__ import write_report, write_tour
from aegis.engine import analyze
from aegis.evidence import Invalid, read
from aegis.review import compare, plan
from tests.test_release import Report

ROOT = Path(__file__).parents[1]


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.output = Path(tmp.name) / "tour"
        self.earlier = analyze(read(ROOT / "fixtures/harbor.json"))
        self.later = analyze(read(ROOT / "fixtures/relay.json"))

    def test_tour_navigation_and_script_integrity(self):
        write_tour(self.output)
        for directory in [self.output, self.output / "relay"]:
            html = (directory / "index.html").read_text()
            doc = Report()
            doc.feed(html)
            for href in doc.links:
                if href.startswith("#"):
                    self.assertIn(href[1:], doc.ids)
                else:
                    resolved = (directory / href).resolve()
                    self.assertTrue(resolved.is_relative_to(self.output.resolve()))
                    self.assertTrue(resolved.is_file(), href)
            script = re.search("<script>(.*?)</script>", html, re.DOTALL)[1]
            digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
            self.assertIn(f"script-src 'sha256-{digest}'", html)
            self.assertNotIn("script-src 'unsafe-inline'", html)
            self.assertEqual(html.count('class="asset"'), 15)
        with self.assertRaises(FileExistsError):
            write_tour(self.output)

    def test_asset_transitions_match_ranking_change(self):
        diff = compare(self.earlier, self.later)
        self.assertEqual((diff["first"], self.later["first"]), ("C5", "R9"))
        changes = {
            (c["id"], c["asset"]): (c["before"]["state"], c["after"]["state"])
            for c in diff["changes"]
        }
        self.assertEqual(changes["R9", "canary"], ("missing observation", "open"))
        self.assertEqual(changes["C5", "edge"], ("stale", "reopened"))
        self.assertEqual(changes["C5", "east"], ("open", "closed"))
        self.assertNotIn(("C5", "west"), changes)

    def test_reject_misleading_comparisons(self):
        with self.assertRaises(Invalid):
            compare(self.later, self.earlier)
        with self.assertRaises(Invalid):
            compare(self.later, self.later)
        with self.assertRaises(Invalid):
            compare(self.earlier, dict(self.later, repository="elsewhere/harbor"))
        self.later["groups"][0]["target"] = "bucket.mirror"
        with self.assertRaises(Invalid):
            compare(self.earlier, self.later)

    def test_scope_drop_is_not_a_closure(self):
        self.later["groups"] = [g for g in self.later["groups"] if g["id"] != "C5"]
        diff = compare(self.earlier, self.later)
        removed = [c for c in diff["changes"] if c["id"] == "C5"]
        self.assertEqual(len(removed), 6)
        self.assertTrue(all(c["after"]["state"] == "out of scope" for c in removed))

    def test_policy_cannot_hide_gaps(self):
        data = read(ROOT / "fixtures/harbor.json")
        data["assets"]["island"]["access"] = "denied"
        results = analyze(data)
        target = next(g for g in results["groups"] if g["id"] == "R9")
        row = next(r for r in target["assets"] if r["asset"] == "island")
        self.assertTrue(row["needs_evidence"])
        self.assertIsNone(row["policy"])
        self.assertEqual(row["state"], "inaccessible")
        self.assertIn("read-only", plan(results))

    def test_action_plan_and_no_positives(self):
        report = plan(self.earlier)
        self.assertIn("Reference only", report)
        self.assertIn("Review before applying", report)
        self.assertIn("rollback", report)
        self.assertIn("vault", report)
        self.assertNotIn("D8.patch", report)
        data = read(ROOT / "fixtures/harbor.json")
        data["observations"] = []
        results = analyze(data)
        write_report(self.output, results)
        self.assertEqual(list(self.output.glob("*.patch")), [])
        self.assertIn("No actionable repair", plan(results))
        self.assertTrue(all(r["needs_evidence"] for g in results["groups"] for r in g["assets"]))

    def test_expiry_and_refresh_are_visible_even_if_score_is_unchanged(self):
        data = read(ROOT / "fixtures/harbor.json")
        data["as_of"] = "2026-01-15T12:01:00Z"
        island = next(r for r in data["observations"] if r["asset"] == "island")
        data["observations"].append(dict(island, at=data["as_of"]))
        acceptance = next(r for r in data["decisions"] if r["asset"] == "island")
        acceptance["until"] = "2026-01-15T12:02:00Z"
        new = analyze(data)
        new["comparison"] = compare(self.earlier, new)
        (delta,) = new["comparison"]["changes"]
        self.assertEqual(delta["after"]["points"], 0)
        self.assertEqual(delta["after"]["until"], acceptance["until"])
        self.assertEqual(delta["after"]["at"], data["as_of"])
        write_report(self.output, new)
        self.assertIn("exception deadline changed", (self.output / "index.html").read_text())

    def test_unlisted_resolution_is_unknown_in_all_views(self):
        data = read(ROOT / "fixtures/harbor.json")
        data["advisories"]["L10"]["fixed"] = "4.0.3"
        result = analyze(data)
        g = next(g for g in result["groups"] if g["id"] == "L10")
        (row,) = g["assets"]
        self.assertEqual(row["state"], "unknown applicability")
        self.assertIsNone(row["history"][-1]["matches"])
        report = next(r for r in result["reports"] if r["advisory"] == "L10")
        self.assertEqual(report["link"], "unknown applicability")
        self.assertFalse(g["coverage"])

    def test_each_simulation_is_a_single_evidence_change(self):
        group = self.earlier["groups"][0]
        west = {n["evidence"]: n["score"] for n in group["sensitivity"] if n["asset"] == "west"}
        self.assertEqual(west, {"Confirm exposure": 14, "Verify a fixed rollout": 9})
        self.assertEqual(group["score"], 13)
        renderer = self.earlier["groups"][1]
        for n in renderer["sensitivity"]:
            if n["asset"] in ("vault", "canary"):
                self.assertEqual(n["score"], 18)
                self.assertEqual(n["rank"], 1)
