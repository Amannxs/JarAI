import unittest
from rag_writer import validate, build_request, retrieve_notes


class RAGTests(unittest.TestCase):
    def test_no_evidence_blocks_request(self):
        with self.assertRaises(ValueError):
            build_request([])
    def test_invalid_ids(self):
        valid = {"headline": {"text":"शीर्षक", "evidence":["a"]},
                 "sentences":[{"text":"मजकूर", "evidence":["a"]}]}
        validate(valid, {"a"})
        for bad in ([], ["b"], [1]):
            with self.assertRaises(ValueError):
                validate({"headline":{"text":"शीर्षक","evidence":bad},"sentences":valid["sentences"]}, {"a"})
    def test_actual_notes_retrieved(self):
        r = retrieve_notes("नागपूर सुरक्षा प्रशिक्षण")
        self.assertTrue(r)
        self.assertTrue(all(x["source_id"] == "2355467" for x in r))


if __name__ == "__main__":
    unittest.main()
