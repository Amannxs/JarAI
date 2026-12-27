import copy
import unittest
from editor import digest, ready


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.story = {"sentence":"तथ्य", "passage":"मूळ पुरावा", "source":"https://example.org", "date":"2026-12-26", "status":"pending", "approved_hash":""}

    def test_review_and_changes(self):
        self.assertFalse(ready(self.story))
        self.story["status"] = "approved"
        self.story["approved_hash"] = digest(self.story)
        self.assertTrue(ready(self.story))
        for key in ("sentence", "passage", "source", "date"):
            changed = copy.deepcopy(self.story)
            changed[key] += " changed"
            self.assertFalse(ready(changed), key)

    def test_missing_or_rejected(self):
        self.assertFalse(ready({}))
        self.story["status"] = "approved"
        self.story["approved_hash"] = digest(self.story)
        self.story["passage"] = ""
        self.assertFalse(ready(self.story))
        self.story["status"] = "rejected"
        self.assertFalse(ready(self.story))


if __name__ == "__main__":
    unittest.main()
