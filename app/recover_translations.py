"""Replay only missing translations from a trusted local JarAI manifest."""
import argparse
import datetime as dt
import json
import os
import re
import progress
from pathlib import Path

import pipeline
from credit_control import Requests, CallLimit
from run_note import write_note


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--spend',action='store_true',required=True)
    parser.add_argument('--unlimited-calls',action='store_true')
    parser.add_argument('--max-calls', type=int, default=240)
    args=parser.parse_args()
    job=os.getenv('JARAI_JOB_ID')
    if job and not re.fullmatch('[a-f0-9]{32}',job):
        parser.error('Invalid job ID')
    if not os.getenv('ANTHROPIC_API_KEY'):
        parser.error('ANTHROPIC_API_KEY missing')
    report=json.loads(args.manifest.read_text())
    if report['model']!=pipeline.MODEL:
        parser.error('Use the same model as the original run')
    folder=args.manifest.parent.parent/(job or 'recovery-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    folder.mkdir()
    print(folder,flush=True)
    languages=['en','hi','mr','hinglish']
    rows={r['id']:r for r in report['stories']}
    requests=pipeline.requests=Requests(pipeline.ROOT/'data'/'model-cache',None if args.unlimited_calls else args.max_calls)
    master=pipeline.make_master()
    report.setdefault('recovery_history',[]).append(dict(
        folder=args.manifest.parent.name,requests=report['requests'],
        errors=report['source_errors'],included=report.get('included'),
        attempts=report.get('recovery_attempts',{})))
    report.setdefault('original_run',report['recovery_history'][0])
    for key in ('pages','page_target','included','parity','fatal_error'):
        report.pop(key,None)
    report.update(run_status='incomplete',source_errors=[],recovery_attempts={})
    def checkpoint():
        report['requests']=dict(sent=requests.calls,reused=requests.hits,limit=requests.maximum)
        progress.update("recovery",sent=requests.calls,reused=requests.hits)
        tmp=folder/'manifest.tmp'
        tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        tmp.replace(folder/'manifest.json')
    try:
        for key in report['english_master']:
            row=rows[key]
            pending=[l for l in languages[1:] if not pipeline.passed(row,l)]
            if not pending:
                continue
            report['recovery_attempts'][key]=pending
            try:
                master.translate_reviewed(row,pending)
            except CallLimit:
                report['source_errors'].append('Request limit reached')
                break
            except ValueError:
                report['source_errors'].append(key+' validation failed')
            checkpoint()
            print(key, pending, [l for l in pending if pipeline.passed(row,l)],requests.calls,flush=True)
        progress.update("layout")
        pipeline.publish_shared(report,folder,languages)
        if not report['source_errors'] and report['page_target']['met'] and not report['parity']['unfilled']:
            report['run_status']='complete'
    except BaseException as exc:
        report['fatal_error']=type(exc).__name__
        raise
    finally:
        checkpoint()
        write_note(folder,report)
    if report['run_status']!='complete':
        raise SystemExit(1)


if __name__=='__main__':
    main()
