import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pipeline
from newspaper_layout import sections, print_edition, SPORT, FRONT, OPINION
from orchestrator import MasterOrchestrator


class DailyTests(unittest.TestCase):
    def test_haiku_payload_before_cache(self):
        with patch.object(pipeline.requests,'send') as send:
            pipeline.ask({'model':pipeline.MODEL,'temperature':0,'top_p':1,'top_k':1})
        payload=send.call_args.args[0]
        self.assertEqual(payload,{'model':'claude-haiku-5-5','thinking':{'type':'disabled'}})

    def test_translate_only_supported_english(self):
        master=MasterOrchestrator(None,None,None,fact_check=True)
        row={'editions':{'en':{'review':{'passed':True},'fact_check':{'all_supported':False}}}}
        with self.assertRaises(ValueError):
            master.translate_reviewed(row,['hi'])

    def test_sections_do_not_duplicate(self):
        rows=[dict(category=c,region='National') for c in
              ['Sports','General','General','General','General','World','Economy','Health']*3]
        rows[2]['image_data']='photo'
        groups=sections(rows)
        self.assertEqual(groups[0][0],FRONT)
        self.assertEqual(groups[0][1][0],2)
        self.assertEqual(groups[-1][0],SPORT)
        self.assertNotIn(OPINION,dict(groups))
        self.assertEqual(sorted(i for _,items in groups for i in items), list(range(len(rows))))

    def test_sparse_print_tracks_real_heights(self):
        rows=[dict(id=str(i),category='General',region='National') for i in range(8)]
        cards=['<article><h2>News</h2><p>'+'Report '*(i*3+2)+'</p></article>' for i in range(8)]
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            self.assertEqual(print_edition(cards,rows,'English','en',folder),1)
            items=json.loads((folder/'en-layout.json').read_text())[0]['layout']
            self.assertEqual(len(items),8)
            self.assertGreater(len({r['h'] for r in items}),1)
            for j,a in enumerate(items):
                for b in items[:j]:
                    self.assertTrue(any(x[k]+x[size]<=y[k] for x,y in [(a,b),(b,a)]
                                        for k,size in [('x','w'),('y','h')]))
