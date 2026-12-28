import unittest
from datetime import date
from preprocess import process, canonical_url

class PreprocessTests(unittest.TestCase):
    def test_tracking_and_sources_preserved(self):
        self.assertEqual(canonical_url('https://news.example/a?utm_source=x&z=2#hi'),'https://news.example/a?z=2')
        row={'id':'1','title':'Market rises','source':'https://news.example/a','date':'2026-12-27',
             'publisher':'A','fragments':['Market rises','Some reporting'], 'photo':''}
        duplicate=dict(row,id='2',source='https://news.example/a?utm_source=test')
        other=dict(row,id='3',source='https://other.example/b',publisher='B')
        rows,audit=process([row,duplicate,other],date(2026,12,27),date(2026,12,27))
        self.assertEqual([r['id'] for r in rows],['1','3'])
        self.assertEqual(rows[1]['possible_related'],['1'])
        self.assertEqual(audit['duplicates'][0]['duplicate_of'],'1')
        self.assertIn('short_source',rows[0]['quality_flags'])
        later=dict(row,id='4',source='https://news.example/later',date='2026-12-28')
        self.assertEqual(len(process([row,later],date(2026,12,27),date(2026,12,28))[0]),2)
        self.assertIn('no_image_url',rows[0]['quality_flags'])

    def test_invalid_and_old(self):
        row={'id':'1','title':'News','source':'https://news.example/a','date':'2026-12-26',
             'publisher':'A','fragments':['news']}
        rows,audit=process([row,dict(row,id='2',date='invalid')],date(2026,12,27),date(2026,12,27))
        self.assertEqual(rows,[])
        self.assertEqual(audit['counts']['invalid'],1)
        self.assertEqual(audit['counts']['outside_date_range'],1)
