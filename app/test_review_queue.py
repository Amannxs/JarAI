import copy
import unittest
from review_queue import decide, status

class HumanReviewTests(unittest.TestCase):
    def setUp(self):
        record={'draft':{'headline':{'text':'School opens','evidence':['p']},
                         'sentences':[{'text':'A school opened.','evidence':['p']}]},
                'evidence':[{'id':'p','passage':'School opened.'}], 'review':{'passed':True}}
        self.row={'id':'a','source':'https://example.org/a','date':'2026-12-27',
                  'publisher':'Publisher','editions':{'en':record}}
        self.report={'stories':[self.row]}

    def test_decision_and_stale_on_edits(self):
        store=decide(self.report,{},'a','en','approved','Editor','Checked source')
        self.assertEqual(status(self.report,store,'a','en'),'approved')
        for mutation in ('draft','evidence','source','photo','review'):
            changed=copy.deepcopy(self.report); r=changed['stories'][0]
            if mutation=='draft': r['editions']['en']['draft']['sentences'][0]['text']='Changed'
            if mutation=='evidence': r['editions']['en']['evidence'][0]['passage']='Changed'
            if mutation=='source': r['source']='https://example.org/b'
            if mutation=='photo': r['photo']='https://example.org/photo.jpg'
            if mutation=='review': r['editions']['en']['review']['passed']=False
            self.assertEqual(status(changed,store,'a','en'),'stale')

    def test_no_silent_or_missing_decisions(self):
        self.assertEqual(status(self.report,{},'a','en'),'pending')
        with self.assertRaises(ValueError): decide(self.report,{},'a','en','approved','','checked')
        with self.assertRaises(ValueError): decide(self.report,{},'missing','en','approved','Editor','checked')
