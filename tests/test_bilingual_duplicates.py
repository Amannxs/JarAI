import unittest
from edition_plan import unique_reports

class BilingualDuplicates(unittest.TestCase):
    def test_same_event_and_unrelated_report(self):
        rows=[{'id':'a','date':'2027-01-01','title':'Boxing Federation of India, Indian Golf Union suspended by Sports Ministry'},
              {'id':'b','date':'2027-01-01','title':'बॉक्सिंग-गोल्फ में आपसी खींचतान: खेल मंत्रालय ने दोनों महासंघों को किया निलंबित'},
              {'id':'c','date':'2027-01-01','title':'Sports Ministry suspends boxing federation'}]
        selected,skipped=unique_reports(rows)
        self.assertEqual([x['id'] for x in selected],['a','c'])
        self.assertEqual(skipped[0]['kept'],'a')
