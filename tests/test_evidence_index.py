import json
import tempfile
import unittest
from pathlib import Path
from evidence_index import build, chunks, save, search
from draft_validation import validate

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.rows=[{'id':'a','source':'https://example.org/a','date':'2026-12-27','publisher':'A',
                    'fragments':['School opening', 'The school opening is planned for December. ' * 40]},
                   {'id':'b','source':'https://example.org/b','date':'2026-12-27','publisher':'B',
                    'fragments':['School closing', 'The school closing was cancelled.']}]

    def test_chunks_preserve_all_content(self):
        text='One sentence. ' * 100
        output=chunks(text,100)
        self.assertTrue(all(len(x)<=100 for x in output))
        self.assertEqual(' '.join(output),' '.join(text.split()))

    def test_scope_ids_and_provenance(self):
        idx=build(self.rows)
        result=search(idx,'school opening','a')
        self.assertTrue(result)
        self.assertTrue(all(x['source_id']=='a' and x['publisher']=='A' and x['url'].endswith('/a') for x in result))
        again=search(idx,'school opening','a')
        self.assertEqual([r['id'] for r in result],[r['id'] for r in again])
        with self.assertRaises(ValueError): search(idx,'school','unknown')
        with self.assertRaises(ValueError): search(idx,'zzzzzz','a')
        with self.assertRaises(ValueError): validate({'headline':{'text':'x','evidence':['fake']},'sentences':[{'text':'x','evidence':['fake']}]},{r['id'] for r in result})

    def test_snapshot_roundtrip(self):
        index=build(self.rows)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'index.json'
            h=save(index,path)
            self.assertEqual(len(h),64)
            self.assertEqual(search(json.loads(path.read_text()),'school','b')[0]['publisher'],'B')

class PipelineIndexTests(unittest.TestCase):
    def test_dry_run_saves_index_without_provider_calls(self):
        import sys
        from unittest.mock import patch
        import pipeline
        row={'id':'a','title':'School opening','source':'https://example.org/a',
             'date':'2026-12-27','publisher':'A','region':'International',
             'fragments':['School opening','The school opening is planned for December.']}
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(sys,'argv',['pipeline','--output',directory]), \
                 patch.object(pipeline,'collect',return_value=([row],[],{'counts':{}})), \
                 patch.object(pipeline,'ask',side_effect=AssertionError('paid call')):
                pipeline.main()
            run=next(Path(directory).iterdir())
            manifest=json.loads((run/'manifest.json').read_text())
            index=json.loads((run/'evidence-index.json').read_text())
            self.assertEqual(index['stories']['a']['source'],row['source'])
            self.assertEqual(manifest['requests']['sent'],0)
            self.assertEqual(manifest['evidence_index']['version'],1)
