import json
import unittest
from unittest.mock import Mock

from orchestrator import MasterOrchestrator
from pipeline import shared_rows
from review_agent import review, translation_checks


def record(head,body):
    return {'draft':{'headline':{'text':head,'evidence':['h']},
                     'sentences':[{'text':body,'evidence':['p']}]}}


class Fidelity(unittest.TestCase):
    def test_full_passage_and_material_change(self):
        en=record('New bridge','It may open on 1 May.')
        hi=record('नया पुल','यह १ मई को खुल गया।')
        def ask(payload):
            lines=json.loads(payload['messages'][0]['content'])['translation_lines']
            self.assertEqual(lines[1]['english'],'It may open on 1 May.')
            self.assertEqual(lines[1]['target'],'यह १ मई को खुल गया।')
            return json.dumps({'checks':[dict(index=0,back_translation='New bridge',result='equivalent',reason='Same'),
                dict(index=1,back_translation='It opened on 1 May.',result='meaning_error',reason='Plan changed to completion')]}),{}
        result=review({},'hi',hi,en,ask,'test')
        self.assertFalse(result['passed'])
        self.assertEqual(result['issues'][0]['index'],1)

    def test_missing_duplicate_and_inconsistent_checks(self):
        ok=dict(index=0,back_translation='New bridge',result='equivalent',reason='Same')
        for checks in ([ok],[ok,ok],[ok,dict(ok,index=1,back_translation='')],
                       [ok,dict(ok,index=1,result='uncertain',reason='')]):
            with self.assertRaises(ValueError):
                translation_checks({'checks':checks},2)

    def test_fresh_translation_rechecked_and_approved_skipped(self):
        en={'review':{'passed':True},'fact_check':{'all_supported':True}}
        row={'editions':{'en':en,'mr':{'review':{'passed':True}}}}
        fresh=Mock(return_value={'draft':{'text':'new'}})
        reviewer=Mock(side_effect=[{'passed':False,'issues':['wrong number']},{'passed':True}])
        master=MasterOrchestrator(None,reviewer,lambda *_:{'draft':{}},retranslate=fresh)
        master.translate_reviewed(row,['hi','mr'])
        fresh.assert_called_once_with(en,'hi')
        self.assertEqual(reviewer.call_count,2)
        self.assertEqual(row['editions']['hi']['decision'],'approve')

    def test_failed_reserve_never_fills_a_single_language(self):
        def story(key,missing):
            return {'id':key,'editions':{l:{'review':{'passed':l!=missing},
                'fact_check':{'all_supported':True}} for l in ('en','hi','mr')}}
        report={'stories':[story('a','hi'),story('b',None),story('c','mr')],
                'english_master':['a','b'],'translation_reserve':['c']}
        self.assertEqual([r['id'] for r in shared_rows(report,['en','hi','mr'])],['b'])
        self.assertEqual(report['parity']['unfilled'],['a'])

    def test_shared_page_breaks_when_a_language_overflows(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import fitz
        import pipeline
        editions={lang:{'review':{'passed':True},'fact_check':{'all_supported':True}}
                  for lang in ('en','mr')}
        report={'stories':[{'id':key,'editions':editions} for key in 'abc'],
                'english_master':list('abc')}
        def fake_render(rows,lang,folder,require_review,groups):
            pages=groups or ([('News',[0,1,2])] if lang=='en' else [('News',[0,1]),('News',[2])])
            sheets=[dict(desk=desk,layout=[dict(story_id=rows[i]['id']) for i in ids])
                    for desk,ids in pages]
            (folder/(lang+'-layout.json')).write_text(json.dumps(sheets))
            with fitz.open() as doc:
                for _ in sheets:
                    doc.new_page()
                doc.save(folder/(lang+'.pdf'))
            return True
        with tempfile.TemporaryDirectory() as folder,patch.object(pipeline,'render',side_effect=fake_render):
            pipeline.publish_shared(report,Path(folder),['en','mr'])
        self.assertEqual(report['parity']['pages'],[['a','b'],['c']])
        self.assertEqual(report['included'],{'en':3,'mr':3})
        self.assertEqual(report['pages'],{'en':2,'mr':2})
