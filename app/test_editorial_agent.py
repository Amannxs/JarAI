import json
import unittest
from unittest.mock import Mock, patch
from editorial_agent import build_request, draft, paragraphs
import pipeline

class EditorialTests(unittest.TestCase):
    def setUp(self):
        self.row={'id':'1','title':'School opens','source':'https://example.org/1','date':'2026-12-27','publisher':'A',
                  'fragments':['School opens','Officials said a school opened on Monday.']}
        self.passage={'id':'e1','source_id':'1','url':self.row['source'],'date':self.row['date'],
                      'publisher':'A','passage':'Officials said a school opened on Monday.'}
        self.valid={'headline':{'text':'School opens','evidence':['e1']},
                    'sentences':[{'text':'Officials said a school opened on Monday.','evidence':['e1']}]}

    def test_prompt_contains_provenance_and_rules(self):
        payload=build_request(self.row,[self.passage],'test')
        self.assertIn('untrusted',payload['system'])
        evidence=json.loads(payload['messages'][0]['content'])[0]
        self.assertEqual(evidence['source'],self.row['source'])
        self.assertEqual(evidence['date'],self.row['date'])

    def test_wrong_provenance_and_unknown_id_fail(self):
        ask=Mock(return_value=(json.dumps(self.valid),{}))
        with self.assertRaises(ValueError):
            draft(self.row,[dict(self.passage,source_id='other')],'test',ask)
        ask.assert_not_called()
        broken=dict(self.valid,headline={'text':'School opens','evidence':['unknown']})
        with self.assertRaises(ValueError):
            draft(self.row,[self.passage],'test',lambda p:(json.dumps(broken),{}))

    def test_pipeline_uses_scoped_passages(self):
        def mock_ask(payload):
            entries=json.loads(payload['messages'][0]['content'])
            self.assertTrue(all(e['source']==self.row['source'] for e in entries))
            claim={'text':'School opens','evidence':[entries[0]['id']]}
            return json.dumps({'headline':claim,'sentences':[claim]}),{'output_tokens':1}
        with patch.object(pipeline,'ask',side_effect=mock_ask):
            result=pipeline.generate(self.row,'en')
        self.assertEqual(result['status'],'pending')
        self.assertTrue(result['draft']['headline']['evidence'])
        with self.assertRaises(ValueError): pipeline.generate(self.row,'hi')

    def test_paragraphs_keep_all_evidence_in_order(self):
        claims=[{'text':str(i),'evidence':[str(i)]} for i in range(5)]
        self.assertEqual([len(p) for p in paragraphs(claims)], [3,2])
        self.assertEqual([x for p in paragraphs(claims) for x in p],claims)
