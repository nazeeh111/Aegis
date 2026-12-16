import json
import os
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from fixtures.generate import generate

ROOT = Path(__file__).parents[1]
SAMPLE = ROOT / "fixtures/harbor.json"


class Report(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
        self.selects = 0
        self.events = []
        self.skip = False

    def handle_starttag(self, tag, attrs):
        self.skip = tag in ("style", "script")
        attributes = dict(attrs)
        if "id" in attributes:
            self.ids.add(attributes["id"])
        if tag == "a":
            self.links.append(attributes["href"])
        if tag == "select":
            self.selects += 1
        if "src" in attributes:
            raise AssertionError("Unexpected external content")

    def handle_data(self, data):
        if not self.skip:
            self.events.append(data)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.report = self.tmp / "report"
        self.source = self.tmp / "source"

    def cli(self, *args, expected=0):
        result = subprocess.run(
            [sys.executable, "-m", "aegis", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, expected, result.stderr)
        return result.stdout + result.stderr

    def test_rebuild_and_apply_all_changes(self):
        bundles = generate(self.source)
        for case, data in bundles.items():
            self.assertEqual(json.loads((ROOT / "fixtures" / f"{case}.json").read_text()), data)
        env = {
            "PATH": os.environ["PATH"],
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        }

        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=self.source, env=env, text=True
            ).strip()

        for case in bundles:
            input_path = ROOT / "fixtures" / f"{case}.json"
            folder = self.tmp / case
            result = json.loads(self.cli(input_path, "--out", folder, "--json"))
            patches = [group for group in result["groups"] if "diff" in group["change"]]
            self.assertEqual(len(patches), 4)
            for group in patches:
                key, change = group["id"], group["change"]
                git("checkout", "-q", "--detach", change["base"])
                patch = str(folder / (key + ".patch"))
                git("apply", "--check", patch)
                git("apply", patch)
                self.assertIn("passed", self.cli(input_path, "--check", key, self.source))
                self.assertEqual(git("diff", "--name-only"), change["file"])
                if key == "C5":
                    self.assertEqual(git("diff", result["head"]), "")
                git("restore", "--", change["file"])
                self.cli(input_path, "--check", key, self.source, expected=2)
                self.assertEqual(git("status", "--porcelain"), "")

    def test_offline_outputs_and_no_clobber(self):
        summary = self.cli(SAMPLE, "--out", self.report)
        self.assertIn("Roll out fixed source", summary)
        self.assertIn("reopened", summary)
        self.assertIn("inaccessible", summary)
        self.assertIn("already exists", self.cli(SAMPLE, "--out", self.report, expected=2))
        parser = Report()
        parser.feed((self.report / "index.html").read_text())
        self.assertEqual(parser.selects, 6)
        self.assertEqual(parser.ids, {s[1:] for s in parser.links if s.startswith("#")})
        for link in parser.links:
            if not link.startswith("#"):
                self.assertTrue((self.report / link).is_file())
        for phrase in (
            "reopened",
            "inaccessible",
            "stale",
            "accepted-risk",
            "suppressed",
            "Review patch",
        ):
            self.assertIn(phrase.casefold(), " ".join(parser.events).casefold())
        data = json.loads((self.report / "evidence.json").read_text())
        self.assertEqual(data["first"], "C5")

    def test_private_metadata_is_dropped_or_rejected(self):
        marker = "sk-" + "synthetic-marker"
        data = json.loads(SAMPLE.read_text())
        data["reports"][0]["message"] = marker
        data["reports"][0]["url"] = "https://example.invalid/" + marker
        data["metadata"] = {"password": marker}
        data["advisories"]["C5"]["description"] = marker
        path = self.tmp / "input.json"
        path.write_text(json.dumps(data))
        self.assertNotIn(marker, self.cli(path, "--out", self.report, "--json"))
        for file in self.report.iterdir():
            self.assertNotIn(marker, file.read_text())
        data["reports"][0]["scanner"] = marker
        path.write_text(json.dumps(data))
        self.assertNotIn(marker, self.cli(path, expected=2))
        data["reports"][0]["scanner"] = "tide"
        data["snapshots"][data["head"]]["package-lock.json"]["key"] = marker
        path.write_text(json.dumps(data))
        self.assertNotIn(marker, self.cli(path, expected=2))

    def test_bad_input_never_echoed(self):
        path = self.tmp / "input.json"
        for payload in ['{"x":1,"x":2}', "bad data", "[]", '{"as_of": "bad"}']:
            path.write_text(payload)
            result = self.cli(path, expected=2)
            self.assertNotIn(payload, result)
            self.assertNotIn("Traceback", result)

    def test_standalone_archive(self):
        from package import build

        archive = self.tmp / "aegis.pyz"
        self.assertEqual(build(archive), build(self.tmp / "second.pyz"))
        for case, first in [("harbor", "C5"), ("relay", "R9")]:
            result = subprocess.check_output(
                [sys.executable, "-I", archive, "--demo", case, "--json", "--out", self.tmp / case],
                cwd=self.tmp,
                text=True,
            )
            self.assertEqual(json.loads(result)["first"], first)
            self.assertTrue((self.tmp / case / "index.html").is_file())
