import datetime as dt
import unittest
from unittest.mock import patch
from pipeline import normalize, collect, rank, category
from retrieval import retrieve


class PipelineTests(unittest.TestCase):
    def test_retrieval_scoped_and_attributed(self):
        a=normalize('An important title','A full source passage with details about the event.','https://example.com/a','2026-12-27','Test publisher','International')
        result=retrieve({a['id']:a},a['title'],a['id'])
        self.assertTrue(result)
        self.assertEqual(result[0]['publisher'],'Test publisher')
        self.assertTrue(all(x['source_id']==a['id'] for x in result))

    def test_today_dedup_and_source_errors(self):
        row=normalize('News title','A source passage containing sufficient detail.','https://example.com/a','2026-12-27','Test','International')
        old=dict(row,id='older',date='2026-12-26')
        with patch('pipeline.collect_maha',return_value=[row,row,old]), patch('pipeline.collect_un',side_effect=OSError), patch('pipeline.collect_dw',return_value=[]):
            result, errors=collect(48,dt.datetime(2026,12,27,12,tzinfo=dt.timezone.utc),today=True)
        self.assertEqual([x['id'] for x in result],[row['id']])
        self.assertEqual(errors,['collect_un: OSError'])

    def test_ranking_world_slot_and_category(self):
        a={'id':'a','region':'Maharashtra','date':'2026-12-27','title':'शाळा शिक्षण','fragments':['शिक्षण']}
        b={'id':'b','region':'International','date':'2026-12-27','title':'Latest','fragments':['UN report']}
        self.assertEqual([x['id'] for x in rank([a,b])],['a','b'])
        self.assertEqual(category(a),'Education')
        self.assertEqual(category(b),'World')

if __name__=='__main__': unittest.main()
