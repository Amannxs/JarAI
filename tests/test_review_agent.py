import json
import unittest
from review_agent import review

class ReviewTests(unittest.TestCase):
    def test_verdict_and_malformed_fail_closed(self):
        row={'source':'https://example.com','date':'2026-12-27'}
        record={'evidence':[{'id':'x','passage':'Source'}], 'draft':{'headline':'example'}}
        good=lambda payload:(json.dumps({'passed':True,'issues':[]}),{'input_tokens':1})
        self.assertTrue(review(row,'en',record,record,good,'test')['passed'])
        bad=lambda payload:('{"passed":true,"issues":["wrong name"]}',{})
        with self.assertRaises(ValueError): review(row,'en',record,record,bad,'test')
