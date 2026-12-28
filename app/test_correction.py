import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from orchestrator import MasterOrchestrator
from correction_agent import correct, validate_revision
from fact_checker import check
import pipeline


def draft(text):
    return {'headline':{'text':text,'evidence':['p']},
            'sentences':[{'text':text+'.','evidence':['p']}]}


class Corrections(unittest.TestCase):
    def test_english_recheck(self):
        verdicts=Mock(side_effect=[{'all_supported':False,'claims':[{'index':0,'status':'insufficient','reason':'date'}]},
                                  {'all_supported':True}])
        row={}
        ask=Mock(return_value=(json.dumps(draft('Bridge opens')),{}))
        agent=MasterOrchestrator(lambda r:dict(draft=draft('Bridge opens Monday'),evidence=[{'id':'p'}]),
            lambda *a:{'passed':True},None,fact_check=verdicts,correct=lambda *a:correct(*a,ask,'mock'))
        agent.process(row,['en'])
        self.assertEqual(verdicts.call_count,2)
        self.assertEqual(row['editions']['en']['decision'],'approve')
        self.assertEqual(row['revisions']['en'][0]['decision'],'rewrite')

    def test_contradiction_stays_held(self):
        fix=Mock()
        master=MasterOrchestrator(lambda row:{},None,None,fact_check=lambda *a:{
            'claims':[{'status':'contradicted'}],'all_supported':False},correct=fix)
        row={}
        master.process(row,['en','hi'])
        fix.assert_not_called()
        self.assertEqual(row['editions']['en']['decision'],'hold')

    def test_only_two_rewrites(self):
        fix=Mock(side_effect=[{'draft':draft('Second')},{'draft':draft('Third')}])
        review=Mock(return_value={'passed':False,'issues':['Bad tense']})
        master=MasterOrchestrator(lambda r:{'draft':draft('First')},review,None,correct=fix)
        row={}
        master.process(row,['en'])
        self.assertEqual((fix.call_count,review.call_count),(2,3))
        self.assertEqual(row['editions']['en']['decision'],'hold')

    def test_translation_repair_alignment(self):
        data={'primary':[{'id':'p'},{'id':'q'}],'language':'hi','master':draft('Bridge opens')}
        valid=draft('पुल खुल गया')
        self.assertEqual(validate_revision(valid,data),valid)
        valid['headline']['evidence']=['q']
        with self.assertRaises(ValueError): validate_revision(valid,data)
        with self.assertRaises(ValueError): validate_revision(draft('Wrong script'),data)

    def test_translation_rechecked_against_original_master(self):
        en=dict(draft=draft('Bridge opens'),evidence=[{'id':'p'}],review={'passed':True})
        row={'editions':{'en':en}}
        review=Mock(side_effect=[dict(passed=False,issues=['wrong tense']),dict(passed=True)])
        ask=Mock(return_value=(json.dumps(draft('पुल खुल गया')),{}))
        master=MasterOrchestrator(None,review,lambda *a:dict(draft=draft('पुल खुलेगा')),
            correct=lambda *a:correct(*a,ask,'mock'))
        master.translate_reviewed(row,['hi'])
        self.assertEqual(review.call_count,2)
        self.assertIs(review.call_args.args[-1],en)
        self.assertTrue(row['editions']['hi']['review']['passed'])
        self.assertEqual(row['revisions']['hi'][0]['decision'],'rewrite')

    def test_unchanged_draft_stays_held(self):
        fix=Mock(return_value={'draft':draft('First')})
        agent=MasterOrchestrator(lambda r:{'draft':draft('First')},
            lambda *a:dict(passed=False,issues=['tense']),None,correct=fix)
        row={}
        agent.process(row,['en'])
        fix.assert_called_once()
        self.assertEqual(row['editions']['en']['decision'],'hold')

    def test_source_score_never_overrides_hold(self):
        record=dict(draft=draft('Bridge opens'),evidence=[dict(id='p',publisher='Example',url='https://example.org/')])
        verdict={'claims':[dict(index=i,status=status,evidence=['p'],reason='test')
                  for i,status in enumerate(['supported','insufficient'])]}
        result=check({},record,[],lambda p:(json.dumps(verdict),{}),'mock')
        self.assertEqual(result['evidence_score']['coverage_percent'],50)
        self.assertFalse(result['all_supported'])


class Backfill(unittest.TestCase):
    def simulate(self,budget):
        rows=[dict(id=k,title='Report '+k,source='https://example.org/'+k,date='2026-12-27',
                   publisher='Example',region='National',photo='',fragments=['Report '+k]) for k in 'abcd']
        stages=[]
        def prepare(row,*args):
            stages.append('en')
            row['editions']['en']=dict(review={'passed':row['id']!='a'},fact_check={'all_supported':True})
        def translate(row,langs):
            stages.append(tuple(langs))
            for lang in langs:
                row['editions'][lang]=dict(review={'passed':lang!='hi' or row['id']!='b'})
        with tempfile.TemporaryDirectory() as folder, patch.object(sys,'argv',[
                'pipeline','--spend','--output',folder,'--limit','2','--max-replacements','2',
                '--max-calls',str(budget),'--languages','en','hi','mr']), patch.dict('os.environ',ANTHROPIC_API_KEY='mock'), \
             patch.object(pipeline,'collect',return_value=(rows,[],{})),patch.object(pipeline,'prepare',side_effect=prepare), \
             patch.object(pipeline,'publish_shared',side_effect=lambda report,folder,langs: (pipeline.shared_rows(report,langs),report.update(page_target={"met":False}))),patch.object(pipeline,'ask',side_effect=AssertionError), \
             patch.object(MasterOrchestrator,'translate_reviewed',side_effect=translate):
            with self.assertRaises(SystemExit):pipeline.main()
            return json.loads(next(Path(folder).glob('*/manifest.json')).read_text()),stages

    def test_freeze_english_then_replace_in_all_languages(self):
        report,stages=self.simulate(100)
        self.assertEqual(stages,['en']*4+[('hi','mr')]*3)
        self.assertEqual(report['english_master'],['b','c'])
        self.assertEqual(report['stories'][-1]['replaces'],{'hi':'b','mr':'b','en':'b'})
        self.assertEqual(report['parity']['story_ids'],['d','c'])
        self.assertFalse(report['parity']['unfilled'])

    def test_skip_replacements_when_tight(self):
        report,_=self.simulate(5)
        self.assertEqual(report['replacements'],[])
        self.assertEqual(report['replacement_stop'],'translation_budget')
