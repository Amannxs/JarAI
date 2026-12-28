import unittest
from draft_validation import validate
from editorial_agent import build_request


class RAGTests(unittest.TestCase):
    def test_no_evidence_blocks_request(self):
        with self.assertRaises(ValueError):
            build_request({}, [], 'test')
    def test_invalid_ids(self):
        valid = {"headline": {"text":"शीर्षक", "evidence":["a"]},
                 "sentences":[{"text":"मजकूर", "evidence":["a"]}]}
        validate(valid, {"a"})
        for bad in ([], ["b"], [1]):
            with self.assertRaises(ValueError):
                validate({"headline":{"text":"शीर्षक","evidence":bad},"sentences":valid["sentences"]}, {"a"})
