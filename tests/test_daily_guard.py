"""Run the workflow reservation script with simulated GitHub responses."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


@unittest.skipUnless(shutil.which("bash") and shutil.which("jq"), "Requires runner shell and jq")
class DailyGuardTest(unittest.TestCase):
    def guard(self, archive="[]", tags=0, requested=True):
        workflow = Path(__file__).resolve().parents[1] / ".github/workflows/daily-newspaper.yml"
        config = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)
        guard = config["jobs"]["reserve"]["steps"][0]["run"]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            result = subprocess.run(["bash", "-c", """
date() { echo 2026-12-31; }
gh() {
    case "$*" in
        *archive.json*) printf "%s" "$ARCHIVE" | base64 ;;
        *matching-refs*) echo "$TAGS" ;;
        *git/refs*) touch reserved ;;
        *) exit 2 ;;
    esac
}
""" + guard], cwd=tmp, capture_output=True, env=dict(os.environ, GH_TOKEN="", ARCHIVE=archive, TAGS=str(tags),
            GITHUB_REPOSITORY="test/repo", GITHUB_OUTPUT="out", HAS_KEY="true",
            GITHUB_STEP_SUMMARY="summary", GITHUB_SHA="abc", REQUESTED=str(requested).lower()))
            return result.returncode, (folder / "reserved").exists(), "generate=true" in (folder / "out").read_text()

    def test_new_day(self):
        self.assertEqual(self.guard('["2026-12-30"]'), (0, True, True))

    def test_no_repeated_spend(self):
        self.assertEqual(self.guard('["2026-12-31"]'), (0, False, False))
        self.assertEqual(self.guard(tags=1), (1, False, False))
        self.assertEqual(self.guard(requested=False), (0, False, False))

    def test_unreadable_archive_blocks_spend(self):
        self.assertEqual(self.guard("null"), (1, False, False))
