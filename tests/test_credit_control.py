import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from credit_control import Requests, CallLimit
from pipeline import prepare, collect
from review_agent import review


class CreditTests(unittest.TestCase):
    def test_cache_survives_restart_and_limit_blocks_changed_request(self):
        payload = {'messages':[{'content':'["Original"]'}], 'model':'test'}
        transport = Mock(return_value=('["Translation"]',{}))
        with tempfile.TemporaryDirectory() as tmp:
            first = Requests(Path(tmp),1)
            first.send(payload,transport)
            second = Requests(Path(tmp),0)
            self.assertTrue(second.send(payload,transport)[1]['cached'])
            with self.assertRaises(CallLimit):
                second.send(dict(payload, model='new'),transport)
            transport.assert_called_once()

    def test_invalid_review_retries_once(self):
        ask = Mock(side_effect=[('{"passed":true,"issues":["bad"]}',{}),
                                ('{"passed":false,"issues":["missing amount"]}',{})])
        record = {'draft':{},'evidence':[]}
        result = review({'source':'url','date':'2026-12-27'},'en',record,record,ask,'test')
        self.assertFalse(result['passed'])
        self.assertEqual(ask.call_count,2)

    def test_english_rejection_stops_spending(self):
        row = {'editions':{}}
        with patch('pipeline.generate',return_value={}), patch('pipeline.check_facts',return_value={'all_supported':True}), patch('pipeline.review',return_value={'passed':False}), patch('pipeline.translate') as translate:
            prepare(row,['hi','mr','hinglish'],[])
            translate.assert_not_called()
            self.assertEqual(list(row['editions']),['en'])

    def test_duplicate_headlines(self):
        import datetime as dt
        today = dt.datetime(2026,12,27,tzinfo=dt.timezone.utc)
        a = dict(id='one',date='2026-12-27',title='City approves 12 new schools!',publisher='Example',source='https://example.org/one',fragments=['Evidence'],photo='')
        b = dict(a,id='two',source='https://example.org/two',title='CITY approves 12 new schools')
        with patch('pipeline.collect_maha',return_value=[a,b]), patch('pipeline.collect_un',return_value=[]), patch('pipeline.collect_dw',return_value=[]):
            self.assertEqual([x['id'] for x in collect(24,today,True)[0]],['one'])


class UnlimitedRequests(unittest.TestCase):
    def test_unlimited_and_disabled_modes_are_distinct(self):
        with tempfile.TemporaryDirectory() as d:
            req = Requests(Path(d), None)
            transport = Mock(return_value=('["ok"]', {}))
            for n in range(3):
                req.send({'model':'test','messages':[{'content':json.dumps([str(n)])}]},transport)
            self.assertEqual(req.calls,3)
            disabled = Requests(Path(d),0)
            with self.assertRaises(CallLimit):
                disabled.send({'model':'test','messages':[{'content':'["new"]'}]},transport)
