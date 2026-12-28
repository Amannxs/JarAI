import json
from pathlib import Path
import tempfile
import unittest
from api.auth import authorize

from fastapi.testclient import TestClient
from api.main import create_app, LANGS, PREFIX


class ReaderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "demo"
        self.folder.mkdir()
        self.app = create_app(self.folder.parent)
        self.app.dependency_overrides[authorize] = lambda: "tester"
        self.client = TestClient(self.app)
        self.url = PREFIX + "/demo"
        records = {l: {"draft": {"headline": {"text": l}, "sentences": [{"text": "News."}]},
                       "review": {"passed": True}, "fact_check": {"all_supported": True}} for l in LANGS}
        row = dict(id="a", date="2026-12-28", publisher="Paper", category="Sports",
                   source="https://example.org", editions=records)
        self.data = dict(run_status="complete", stories=[row, dict(row, id="hidden", image_data="data:image/jpeg;base64,/9j/")],
                         parity=dict(pages=[["a"]], story_ids=["a"], unfilled=[]),
                         pages=dict.fromkeys(LANGS, 1), included=dict.fromkeys(LANGS, 1))
        for lang in LANGS:
            (self.folder / f"{lang}-layout.json").write_text('[{"layout":[{"story_id":"a"}]}]')
        self.save()

    def save(self):
        (self.folder / "manifest.json").write_text(json.dumps(self.data))

    def test_private_fields_and_missing_files(self):
        for lang in LANGS:
            result = self.client.get(f"{self.url}/{lang}")
            self.assertEqual(result.json()["pages"][0]["stories"][0]["headline"], lang)
            self.assertNotIn("review", result.text)
            self.assertNotIn("hidden", result.text)
            self.assertIsNone(result.json()["pdf_url"])
        self.assertEqual(self.client.get(self.url + "/images/hidden").status_code, 404)
        self.assertEqual(self.client.get(self.url + "/en/pdf").status_code, 404)
        self.assertEqual(self.client.get(self.url + "/fr").status_code, 422)
        self.assertEqual(self.client.get(PREFIX + "/unknown/en").status_code, 404)

    def test_incomplete_and_rejected_do_not_leak(self):
        self.data["run_status"] = "incomplete"
        self.save()
        self.assertEqual(self.client.get(PREFIX).json(), [])
        self.data["run_status"] = "complete"
        self.data["stories"][0]["editions"]["mr"]["review"]["passed"] = False
        self.save()
        self.assertEqual(self.client.get(self.url + "/en").status_code, 404)

    def test_changed_layout_blocks_entire_run(self):
        self.assertEqual(len(self.client.get(PREFIX).json()), 1)
        (self.folder / "hi-layout.json").write_text('[{"layout":[{"story_id":"hidden"}]}]')
        self.assertEqual(self.client.get(PREFIX).json(), [])

    def test_anonymous_reader_cannot_access_drafts(self):
        self.app.dependency_overrides.clear()
        for path in (PREFIX, self.url+"/en", self.url+"/en/pdf", self.url+"/images/a"):
            response = self.client.get(path)
            self.assertEqual(response.status_code,401)
            self.assertIn("no-store", response.headers["cache-control"])
        self.assertEqual(self.client.get("/healthz").status_code,200)
