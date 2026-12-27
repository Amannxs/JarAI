import unittest
from orchestrator import MasterOrchestrator
from credit_control import CallLimit

class MasterTests(unittest.TestCase):
    def test_english_rejection_blocks_translation(self):
        translations=[]
        master=MasterOrchestrator(lambda r:{'draft':{}}, lambda *args:{'passed':False},
                                  lambda e,l:translations.append(l))
        row={'id':'1'}
        master.process(row,['en','hi','mr'])
        self.assertEqual(translations,[])
        self.assertEqual([e['status'] for e in row['stage_history']],
                         ['started','complete','started','needs_review','blocked','blocked'])

    def test_partial_success_survives_budget_failure(self):
        def translate(english,lang):
            if lang=='hi': raise CallLimit('limit')
            return {'draft':{'lang':lang}}
        master=MasterOrchestrator(lambda r:{'draft':{}},lambda *args:{'passed':True},translate)
        row={'id':'1'}
        with self.assertRaises(CallLimit): master.process(row,['en','hi','mr'])
        self.assertIn('mr',row['editions'])
        self.assertIn('failed',[x['status'] for x in row['stage_history'] if x.get('language')=='hi'])

    def test_provider_failure_records_state(self):
        def fail(row): raise ValueError('private source content')
        row={}
        with self.assertRaises(ValueError): MasterOrchestrator(fail,None,None).process(row,['en'])
        self.assertEqual(row['stage_history'][-1]['detail'],'ValueError')
        self.assertNotIn('private source content',str(row['stage_history']))

class PipelineIntegrationTests(unittest.TestCase):
    def test_master_is_connected_to_pipeline_without_network(self):
        from unittest.mock import patch
        import pipeline
        evidence={'id':'e','source_id':'s','passage':'Evidence text','url':'https://example.org','date':'2026-12-27'}
        claim={'text':'Headline','evidence':['e']}
        record={'draft':{'headline':claim,'sentences':[claim]},'evidence':[evidence],'status':'pending'}
        row={'id':'s','source':'https://example.org','date':'2026-12-27','editions':{}}
        verdict={'passed':True,'issues':[]}
        with patch.object(pipeline,'generate',return_value=record), patch.object(pipeline,'review',return_value=verdict), patch.object(pipeline,'check_facts',return_value={'all_supported':True}), patch.object(pipeline,'translate_edition',side_effect=lambda base,lang,*args:dict(base,translated_from='en')):
            pipeline.prepare(row,['en','hi','mr','hinglish'],[])
        self.assertEqual(set(row['editions']),{'en','hi','mr','hinglish'})
        self.assertTrue(all(v['review']['passed'] for v in row['editions'].values()))
        self.assertEqual(sum(event['status']=='passed' for event in row['stage_history']),4)
