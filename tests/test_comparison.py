import json
import unittest
from unittest.mock import patch
import comparison
import official_sources as sources
import pipeline
from evidence_index import build


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.a = dict(id='a',publisher='News',source='https://example.org/a',
                      date='2026-12-27',fragments=['Bank statement','Statement issued.'])
        self.b = dict(self.a,id='b',publisher='RBI',source='https://www.rbi.org.in/b',
                      fragments=['बैंक का बयान','बैंक ने बयान जारी किया।','Extra'])
        self.index = build([self.a,self.b])

    def test_cross_script_candidates_reach_checker_without_auto_approval(self):
        links = comparison.matches(self.index,[dict(source_ids=['a','b'])])
        extra = comparison.candidates(self.a,self.index,links['a'])
        self.assertEqual([e['passage'] for e in extra],self.b['fragments'][:2])
        row = dict(self.a,_comparison=extra)
        primary = dict(id='primary',url=self.a['source'],publisher='News',passage='Bank statement')
        english = dict(evidence=[primary],draft=dict(headline=dict(text='Bank statement'),sentences=[]))
        def ask(payload):
            data=json.loads(payload['messages'][0]['content'])
            self.assertEqual(data['evidence'][0]['role'],'primary')
            self.assertTrue(data['evidence'][1]['official'])
            self.assertEqual(data['evidence'][1]['role'],'candidate')
            return json.dumps(dict(claims=[dict(index=0,status='supported',reason='Test',material_elements=['bank statement'],
                                                evidence=[extra[0]['id']])])),{}
        with patch.object(pipeline,'ask',side_effect=ask):
            result=pipeline.make_master().fact_check(row,english)
        self.assertFalse(result['all_supported'])
        self.assertEqual(result['claims'][0]['status'],'insufficient')

    def test_same_day_and_different_publishers_only(self):
        for change in [dict(publisher='News'),dict(source=self.a['source']),dict(date='2026-12-26')]:
            index=build([self.a,dict(self.b,**change)])
            self.assertEqual(comparison.candidates(self.a,index,{'b':'semantic'}),[])

    def test_exact_fallback_and_limits(self):
        records=[dict(self.a,id=str(n),publisher=str(n),source='https://example.org/'+str(n))
                 for n in range(6)]
        index=build([self.a,*records])
        extra=comparison.candidates(self.a,index,comparison.matches(index)['a'])
        self.assertEqual(len(extra),6)
        self.assertEqual({x['match'] for x in extra},{'exact_title'})

    def test_feed_dates_and_host(self):
        def rss(link,stamp):
            return f'''<rss><channel><item><title>News</title><link>{link}</link>
             <description>A dated update published by this organisation.</description>
             <pubDate>{stamp}</pubDate></item></channel></rss>'''
        self.assertFalse(sources.official('RBI','https://www.rbi.org.in.example.org/a'))
        for publisher,url,stamp,reason in [
                ('PIB','https://pib.gov.in/a','','invalid_date'),
                ('WHO','https://www.who.int/news/item/27-08-2020-example',
                 'Sat, 10 Oct 2026 07:49:45 Z','date_conflict')]:
            rows,stats=sources.parse(rss(url,stamp),publisher,pipeline.normalize)
            self.assertEqual(rows,[])
            self.assertEqual(stats[reason],1)
        rows,_=sources.parse(rss('https://www.rbi.org.in/i','Fri, 25 Dec 2026 23:00:00'),
                             'RBI',pipeline.normalize)
        self.assertEqual(rows[0]['date'],'2026-12-25')

    def test_official_sources_are_comparison_only(self):
        import sys
        import tempfile
        from pathlib import Path
        from unittest.mock import Mock
        reference=dict(self.b,title='Bank statement',fragments=self.a['fragments'],region='National')
        primary=dict(self.a,title='Bank statement',region='National')
        with tempfile.TemporaryDirectory() as folder, patch.object(
                pipeline,'collect',return_value=([reference,primary],["PIB: HTTPError"],{})), patch.object(
                sys,'argv',['pipeline','--official','--output',folder]), patch.object(
                pipeline,'ask',side_effect=AssertionError):
            pipeline.main()
            run=next(Path(folder).iterdir())
            manifest=json.loads((run/'manifest.json').read_text())
            self.assertEqual([s['id'] for s in manifest['stories']],['a'])
            self.assertEqual(manifest['comparison']['with_official_candidates'],1)
            self.assertEqual(manifest['requests']['sent'],0)
            self.assertEqual(manifest['run_status'],'collection_complete')
            self.assertEqual(manifest['feed_warnings'],['PIB: HTTPError'])
            self.assertIn('PIB: HTTPError',(run/'orchestrator-note.txt').read_text())
        get=Mock(side_effect=[OSError('network'),b'<rss><channel/></rss>'])
        with patch.dict(sources.FEEDS,{'RBI':'https://www.rbi.org.in/feed'},clear=True):
            _,audit=sources.collect(get,pipeline.normalize)
        self.assertEqual(get.call_count,2)
        self.assertEqual(audit['RBI']['parsed'],0)
