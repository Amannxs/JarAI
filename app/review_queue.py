"""Inspect and record manual decisions for daily draft editions."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def fingerprint(row, lang):
    record=row['editions'][lang]
    data={'draft':record['draft'], 'evidence':record['evidence'],
          'source':row['source'], 'date':row['date'], 'publisher':row['publisher'],
          'title':row.get('title',''), 'region':row.get('region',''), 'category':row.get('category',''),
          'rights_review':row.get('rights_review'),
          'photo':row.get('photo',''), 'image_data':row.get('image_data',''),
          'ai_review':record.get('review'),
          'english_draft':row['editions'].get('en',{}).get('draft'),
          'english_review':row['editions'].get('en',{}).get('review'),
          'fact_check':row['editions'].get('en',{}).get('fact_check')}
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def get_story(report, identifier, lang):
    matches=[r for r in report['stories'] if r['id']==identifier]
    if len(matches)!=1 or lang not in matches[0].get('editions',{}):
        raise ValueError('Story or edition not found')
    return matches[0]


def decide(report, decisions, identifier, lang, decision, reviewer, note):
    if decision not in ('approved','rejected') or not reviewer.strip() or not note.strip():
        raise ValueError('Decision, reviewer and note required')
    row=get_story(report,identifier,lang)
    decisions.setdefault('decisions',{})[identifier+':'+lang]={
        'decision':decision,'reviewer':reviewer.strip(),'note':note.strip(),
        'fingerprint':fingerprint(row,lang),'time':datetime.now(timezone.utc).isoformat()}
    return decisions


def status(report, decisions, identifier, lang):
    row=get_story(report,identifier,lang)
    current=decisions.get('decisions',{}).get(identifier+':'+lang)
    if not current: return 'pending'
    if current.get('fingerprint')!=fingerprint(row,lang): return 'stale'
    return current['decision']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('list')
    export=sub.add_parser('export'); export.add_argument('lang',choices=['en','hi','mr','hinglish'])
    show=sub.add_parser('show'); show.add_argument('id'); show.add_argument('lang')
    choose=sub.add_parser('decide'); choose.add_argument('id'); choose.add_argument('lang')
    choose.add_argument('decision',choices=['approved','rejected']); choose.add_argument('--reviewer',required=True); choose.add_argument('--note',required=True)
    args=p.parse_args(); report=json.loads((args.folder/'manifest.json').read_text(encoding='utf8'))
    path=args.folder/'human-review.json'
    decisions=json.loads(path.read_text(encoding='utf8')) if path.exists() else {'decisions':{}}
    if args.action=='list':
        for row in report['stories']:
            for lang in row.get('editions',{}):
                print(row['id'],lang,status(report,decisions,row['id'],lang), row['editions'][lang].get('review',{}).get('passed'),row['title'])
    elif args.action=='export':
        from pipeline import render
        selected=[r for r in report['stories'] if args.lang in r.get('editions',{})
                  and status(report,decisions,r['id'],args.lang)=='approved']
        output=args.folder/'human-reviewed'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        output.mkdir(parents=True,exist_ok=False)
        if not render(selected,args.lang,output,require_review=True):
            print('No currently approved stories passed automated review.')
        else:
            print('Saved reviewed draft to',output/(args.lang+'.pdf'))
    elif args.action=='show':
        row=get_story(report,args.id,args.lang)
        print(json.dumps({'source':row['source'],'date':row['date'],'publisher':row['publisher'],
            'photo':row.get('photo',''),'draft':row['editions'][args.lang],
            'fact_check':row['editions'].get('en',{}).get('fact_check'),
            'human_status':status(report,decisions,args.id,args.lang)},ensure_ascii=False,indent=2))
    else:
        decide(report,decisions,args.id,args.lang,args.decision,args.reviewer,args.note)
        temp=path.with_suffix('.tmp'); temp.write_text(json.dumps(decisions,ensure_ascii=False,indent=2),encoding='utf8'); temp.replace(path)
        print('Decision recorded locally.')

if __name__=='__main__': main()
