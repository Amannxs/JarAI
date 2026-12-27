import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import semantic


class SemanticTests(unittest.TestCase):
    def test_guardrails(self):
        def match(text, date='2026-12-27'):
            return semantic.compatible({'date':'2026-12-27','passage':'Pune 15 schools'},
                                       {'date':date,'passage':text},.98,.96)
        self.assertTrue(match('पुण्यात १५ शाळा'))
        self.assertFalse(match('मुंबईत १५ शाळा'))
        self.assertFalse(match('पुण्यात १६ शाळा'))
        self.assertFalse(match('Pune 15 schools','2026-12-26'))

    @unittest.skipUnless(importlib.util.find_spec('faiss'),'optional FAISS dependency')
    def test_scope_search_and_non_transitive_events(self):
        import numpy as np
        stories = {k:dict(fragments=[k,k],source='https://example.org/'+k,
                          date='2026-12-27',publisher=k) for k in 'abc'}
        # A and C both match B. The end points do not match one another.
        angles = np.array([-.29,0,.29])
        v = np.zeros((3,384),dtype='float32')
        v[:,0],v[:,1] = np.cos(angles),np.sin(angles)
        with tempfile.TemporaryDirectory() as tmp, patch.object(semantic,'Encoder') as encoder:
            folder=Path(tmp)
            encoder.return_value.encode.side_effect=[v,v[2:]]
            result=semantic.build({'stories':stories},folder)
            self.assertEqual(result['passages'],3)
            self.assertEqual(result['candidates'],1)
            self.assertEqual(len(result['events']),2)
            self.assertEqual(semantic.query(folder,'sample',1)[0]['source_id'],'c')
            for sid,items in semantic.scoped_passages(folder).items():
                self.assertEqual([e['source_id'] for e in items],[sid])
