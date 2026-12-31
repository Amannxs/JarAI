import unittest

from pipeline import layout_ready


class PageOverflowTests(unittest.TestCase):
    def issue(self, count):
        return {"pages": dict.fromkeys(("en", "mr", "hi", "hinglish"), count),
                "parity": {"pages": [[str(i)] for i in range(count)], "unfilled": []}}

    def test_extra_pages_keep_reviewed_stories(self):
        for count in (8, 10, 11, 12, 15):
            self.assertTrue(layout_ready(self.issue(count)))

    def test_short_mismatched_or_pending_issue_is_not_ready(self):
        self.assertFalse(layout_ready(self.issue(7)))
        self.assertFalse(layout_ready(self.issue(16)))
        report = self.issue(11)
        report["pages"]["mr"] = 10
        self.assertFalse(layout_ready(report))
        report = self.issue(11)
        report["parity"]["unfilled"] = ["story"]
        self.assertFalse(layout_ready(report))
