import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pipeline
from run_note import make_note

class RunNoteTests(unittest.TestCase):
    def test_summary_does_not_claim_work_that_did_not_happen(self):
        text=make_note({'paid':False,'stories':[{'editions':{},'stage_history':[]}], 'requests':{'sent':0}})
        self.assertIn('collection only',text)
        self.assertIn('English drafts: 0',text)
        self.assertIn('PDFs: not generated',text)
        self.assertNotIn('claims verified',text)

    def test_dry_run_writes_summary_without_calls(self):
        row={'id':'1','title':'News report','source':'https://example.org/a','date':'2026-12-27',
             'publisher':'Test','region':'International','fragments':['News report','News report with enough detail.']}
        with tempfile.TemporaryDirectory() as d, patch.object(sys,'argv',['pipeline','--output',d]), \
             patch.object(pipeline,'collect',return_value=([row],[],{'counts':{}})), \
             patch.object(pipeline,'ask',side_effect=AssertionError('paid call')):
            pipeline.main()
            folder=next(Path(d).iterdir())
            note=(folder/'orchestrator-note.txt').read_text()
            report=json.loads((folder/'manifest.json').read_text())
            self.assertEqual(report['run_status'],'collection_complete')
            self.assertIn('Selected stories: 1',note)
            self.assertIn('Model requests sent: 0',note)

    def test_fatal_collection_error_writes_incomplete_note(self):
        with tempfile.TemporaryDirectory() as d, patch.object(sys,'argv',['pipeline','--output',d]), \
             patch.object(pipeline,'collect',side_effect=RuntimeError('private content')):
            with self.assertRaises(RuntimeError): pipeline.main()
            folder=next(Path(d).iterdir())
            note=(folder/'orchestrator-note.txt').read_text()
            self.assertIn('Run stopped: RuntimeError',note)
            self.assertIn('Status: incomplete',note)
            self.assertNotIn('private content',note)

    def test_paid_failure_saves_note_and_previous_results(self):
        row={'id':'1','title':'News','source':'https://example.org/a','date':'2026-12-27',
             'publisher':'Test','region':'International','fragments':['News'], 'photo':''}
        def fake_prepare(row,languages,errors):
            row['editions']['en']={'draft':{},'review':{'passed':True}}
            raise ValueError('bad output')
        with tempfile.TemporaryDirectory() as d, patch.dict('os.environ',{'ANTHROPIC_API_KEY':'test'}), \
             patch.object(sys,'argv',['pipeline','--output',d,'--spend','--languages','en']), \
             patch.object(pipeline,'collect',return_value=([row],[],{'counts':{}})), \
             patch.object(pipeline,'prepare',side_effect=fake_prepare), patch.object(pipeline,'render',return_value=False):
            with self.assertRaises(SystemExit): pipeline.main()
            folder=next(Path(d).iterdir())
            report=json.loads((folder/'manifest.json').read_text())
            self.assertIn('en',report['stories'][0]['editions'])
            self.assertIn('Collection aur processing errors: 1', (folder/'orchestrator-note.txt').read_text())
