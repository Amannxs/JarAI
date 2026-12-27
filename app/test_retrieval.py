import unittest
from retrieval import retrieve

class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.stories = {
            "1":{"fragments":["नागपूरमध्ये सुरक्षा प्रशिक्षण कार्यक्रम झाला","नागपूरमध्ये सुरक्षा प्रशिक्षण कार्यक्रम झाला"],"source":"https://example.org/a","date":"2026-12-26"},
            "2":{"fragments":["दिल्ली येथे शिक्षण कर्ज योजना जाहीर झाली"],"source":"https://example.org/b","date":"2026-12-25"},
        }
    def test_relevant_and_deduplicated(self):
        found=retrieve(self.stories,"नागपूर सुरक्षा प्रशिक्षण")
        self.assertEqual(sum(x["source_id"] == "1" for x in found),1)
        self.assertEqual(found[0]["source_id"],"1")
        self.assertEqual(found[0]["url"],"https://example.org/a")
    def test_scope_and_no_match(self):
        self.assertTrue(all(x["source_id"] == "2" for x in retrieve(self.stories,"नागपूर सुरक्षा",source_id="2")))
        self.assertEqual(retrieve(self.stories,"?!"),[])
    def test_no_match_is_not_forced(self):
        self.assertEqual(retrieve(self.stories,"zzzzzz"),[])
    def test_stable_id(self):
        self.assertEqual(retrieve(self.stories,"नागपूर")[0]["id"],retrieve(self.stories,"सुरक्षा")[0]["id"])

if __name__=="__main__": unittest.main()
