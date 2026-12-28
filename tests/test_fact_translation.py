import json
import unittest
from unittest.mock import Mock
from fact_checker import check, validate_fact_result
from translation_agent import translate_edition
from orchestrator import MasterOrchestrator
from credit_control import Requests
from tempfile import TemporaryDirectory
from pathlib import Path

class FactAndTranslationTests(unittest.TestCase):
    def setUp(self):
        self.row={'id':'a','source':'https://example.org/a','date':'2026-12-27'}
        self.evidence={'id':'p','source_id':'a','url':self.row['source'],'date':self.row['date'],'publisher':'A','passage':'A school was proposed.'}
        self.claim={'text':'A school was proposed.','evidence':['p']}
        self.english={'status':'pending','draft':{'headline':self.claim,'sentences':[self.claim]},'evidence':[self.evidence],'review':{'passed':True}}
        self.verdict={'claims':[{'index':i,'status':'supported','evidence':['p'],'reason':'The passage supports it.'} for i in range(2)]}

    def test_verdict_and_incomplete_unknown_or_fake_indices_rejected(self):
        result=check(self.row,self.english,[],lambda p:(json.dumps(self.verdict),{}),'mock')
        self.assertTrue(result['all_supported'])
        self.assertEqual(result['independent_verification'],'not_established')
        for claims in (self.verdict['claims'][:1], [dict(self.verdict['claims'][0],evidence=['fake']),self.verdict['claims'][1]],
                       [self.verdict['claims'][0],dict(self.verdict['claims'][1],index=0)]):
            with self.assertRaises(ValueError): validate_fact_result({'claims':claims},2,{'p'})

    def test_unresolved_blocks_translation(self):
        translation=Mock()
        master=MasterOrchestrator(lambda r:self.english,lambda *args:{'passed':True},translation,
            fact_check=lambda *args:{'all_supported':False})
        row={}; master.process(row,['en','hi'])
        translation.assert_not_called()
        self.assertEqual(row['stage_history'][-1]['status'],'blocked')

    def test_translation_preserves_evidence_and_does_not_mutate(self):
        response=json.dumps(['स्कूल का प्रस्ताव','एक स्कूल का प्रस्ताव दिया गया।'])
        translated=translate_edition(self.english,'hi',lambda *args:(response,{}))
        self.assertEqual(translated['draft']['headline']['evidence'],['p'])
        self.assertEqual(translated['draft']['sentences'][0]['evidence'],['p'])
        self.assertEqual(self.english['draft']['headline']['text'],'A school was proposed.')
        self.assertNotIn('review',translated)
        self.assertEqual(translated['translation_status'],'pending_review')

    def test_fact_response_cached(self):
        with TemporaryDirectory() as d:
            req=Requests(Path(d),1)
            calls=Mock(return_value=(json.dumps(self.verdict),{}))
            ask=lambda p:req.send(p,calls)
            check(self.row,self.english,[],ask,'mock')
            check(self.row,self.english,[],ask,'mock')
            self.assertEqual(calls.call_count,1)
            self.assertEqual(req.hits,1)

class IntegratedFlowTests(unittest.TestCase):
    def test_fact_check_receives_rag_evidence_and_translation_waits(self):
        from unittest.mock import patch
        import pipeline
        row={'id':'a','title':'School','source':'https://example.org/a','publisher':'A',
             'date':'2026-12-27','fragments':['School','A school was proposed.'],'editions':{},
             '_all_evidence_index':{'stories':{}}}
        evidence={'id':'p','source_id':'a','url':row['source'],'date':row['date'],'publisher':'A','passage':'A school was proposed.'}
        claim={'text':'A school was proposed.','evidence':['p']}
        english={'draft':{'headline':claim,'sentences':[claim]},'evidence':[evidence],'status':'pending'}
        verdict={'claims':[{'index':i,'status':'supported','evidence':['p'],'reason':'Supported','material_elements':['school']} for i in range(2)]}
        def fake_ask(payload):
            inp=json.loads(payload['messages'][0]['content'])
            self.assertEqual(inp['evidence'][0]['url'],row['source'])
            return json.dumps(verdict),{}
        with patch.object(pipeline,'generate',return_value=english),patch.object(pipeline,'ask',side_effect=fake_ask), \
             patch.object(pipeline,'review',return_value={'passed':True}), \
             patch.object(pipeline,'translate_edition',side_effect=lambda en,lang,req:dict(en,translated_from='en')):
            pipeline.prepare(row,['en','hi'],[])
        self.assertTrue(row['editions']['en']['fact_check']['all_supported'])
        self.assertEqual(row['editions']['hi']['translated_from'],'en')
        self.assertEqual([s['status'] for s in row['stage_history'] if s['stage']=='fact_check'],['started','source_supported'])

class MaterialFactTests(unittest.TestCase):
    def test_structured_elements_and_unresolved_claim(self):
        evidence={'id':'p','source_id':'a','url':'https://example.org/a','date':'2026-12-27',
                  'publisher':'Test','passage':'A proposed school has 200 places.'}
        headline={'text':'School proposed','evidence':['p']}
        body={'text':'A school with 200 places is proposed.','evidence':['p']}
        record={'evidence':[evidence],'draft':{'headline':headline,'sentences':[body]}}
        def fake(payload):
            data=json.loads(payload['messages'][0]['content'])
            self.assertEqual(data['claims'],['School proposed','A school with 200 places is proposed.'])
            schema=payload['output_config']['format']['schema']
            self.assertIn('material_elements',schema['properties']['claims']['items']['required'])
            self.assertIn('Equivalent translations',payload['system'])
            return json.dumps({'claims':[
                {'index':0,'status':'supported','evidence':['p'],'reason':'Proposed school','material_elements':['school','proposed']},
                {'index':1,'status':'insufficient','evidence':[],'reason':'Capacity unresolved','material_elements':['200 places']}
            ]}),{}
        result=check({},record,[],fake,'claude-haiku-5-5')
        self.assertFalse(result['all_supported'])
        self.assertEqual(result['claims'][1]['material_elements'],['200 places'])
