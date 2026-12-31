"""Build a source-linked draft edition from live feeds. API calls are paid."""
import argparse
import progress
import base64
import concurrent.futures
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
from io import BytesIO
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from language_guard import ensure_language, matches
from orchestrator import MasterOrchestrator
from correction_agent import correct
from run_note import write_note
from editorial_agent import draft as editorial_draft, paragraphs
from fact_checker import check as check_facts
from translation_agent import translate_edition
from preprocess import process
import private_feeds
import comparison
import official_sources
from ranking import rank, matching, balance_selection
from edition_plan import unique_reports, MIN_PAGES, MAX_PAGES, PUBLISH_MAX_PAGES, publishable_size
from review_agent import review
from credit_control import Requests, CallLimit
from evidence_index import build as build_evidence_index, save as save_evidence_index, search as search_evidence_index
from draft_validation import validate
from source_text import clean

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'claude-haiku-5-5'
WP = 'https://www.mahasamvad.in/wp-json/wp/v2/posts?per_page=100'
UN = 'https://news.un.org/feed/subscribe/en/news/all/rss.xml'
DW = 'https://rss.dw.com/rdf/rss-en-world'
LANG = {'en':'English','hi':'Hindi (Devanagari)','mr':'Marathi (Devanagari)','hinglish':'Hinglish (Roman script)'}


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent':'JarAI student project/1.0'})
    with urllib.request.urlopen(req, timeout=35) as f:
        return f.read(8_000_000)


def normalize(title, body, url, date, publisher, region, photo=''):
    if not title or not body or urlsplit(url).scheme != 'https' or not date:
        return None
    fragments = [clean(title)] + [p.strip() for p in body.split('\n') if len(p.strip()) > 30][:11]
    if len(fragments)==1 and clean(body) and clean(body)!=fragments[0]:
        fragments.append(clean(body))
    return {'id':hashlib.sha256(url.encode()).hexdigest()[:16], 'title':clean(title),
            'fragments':fragments, 'source':url, 'date':date, 'publisher':publisher,
            'region':region, 'photo':photo}


def collect_maha():
    rows=[]
    for p in json.loads(get(WP)):
        body=p['content']['rendered']
        paras=[clean(s) for s in re.findall(r'<p\b[^>]*>(.*?)</p>',body,re.S)]
        if not any(paras):
            paras=[clean(body.replace('</div>', ' '))]
        images=re.findall(r'<img\b[^>]*?\ssrc="([^"]+)',body)
        photo=images[0].replace('http://','https://',1) if images else ''
        if photo and urlsplit(photo).hostname not in ('mahasamvad.in','www.mahasamvad.in'):
            photo=''
        r=normalize(p['title']['rendered'],'\n'.join(paras),p['link'],p['date'][:10], 'Mahasamvad','Maharashtra',photo)
        if r: rows.append(r)
    return rows


def collect_un():
    rows=[]
    for item in ET.fromstring(get(UN)).findall('./channel/item'):
        title=item.findtext('title','')
        desc=clean(item.findtext('description',''))
        url=item.findtext('link','')
        try: date=parsedate_to_datetime(item.findtext('pubDate','')).astimezone(dt.timezone(dt.timedelta(hours=5,minutes=30))).date().isoformat()
        except (TypeError,ValueError): continue
        enclosure=item.find('enclosure')
        photo=enclosure.get('url','') if enclosure is not None else ''
        r=normalize(title,desc,url,date,'UN News','International',photo)
        if r: rows.append(r)
    return rows


def collect_dw():
    ns = {'rss':'http://purl.org/rss/1.0/', 'dc':'http://purl.org/dc/elements/1.1/'}
    rows = []
    for item in ET.fromstring(get(DW)).findall('rss:item', ns):
        try:
            date = dt.datetime.fromisoformat(item.findtext('dc:date', '', ns).replace('Z', '+00:00'))
            date = date.astimezone(dt.timezone(dt.timedelta(hours=5,minutes=30))).date().isoformat()
        except ValueError:
            continue
        row = normalize(item.findtext('rss:title', '', ns), clean(item.findtext('rss:description', '', ns)),
                        item.findtext('rss:link', '', ns), date, 'DW', 'International')
        if row: rows.append(row)
    return rows


def collect(hours, now=None, today=False, include_audit=False, include_private=False, include_official=False):
    now=now or dt.datetime.now(dt.timezone.utc)
    # Feed dates have day precision for Maharashtra. Include the boundary day.
    india=dt.timezone(dt.timedelta(hours=5,minutes=30))
    day=now.astimezone(india).date()
    cutoff=day if today else (now-dt.timedelta(hours=hours)).astimezone(india).date()
    result=[]
    errors=[]
    for name,fn in (('collect_maha',collect_maha),('collect_un',collect_un),('collect_dw',collect_dw)):
        try: result.extend(fn())
        except (OSError,ValueError,KeyError,ET.ParseError) as exc: errors.append(f'{name}: {type(exc).__name__}')
    feed_stats=[]
    if include_private:
        private_rows,feed_stats,feed_errors=private_feeds.collect(normalize)
        result.extend(private_rows)
        errors.extend(f"{e['publisher']} {e['feed']}: {e['error']}" for e in feed_errors)
    official_audit={}
    if include_official:
        additional,official_audit=official_sources.collect(get,normalize)
        result.extend(additional)
        errors.extend(f"{name}: {stats['error']}" for name,stats in official_audit.items() if 'error' in stats)
    unique, audit = process(result, cutoff, day)
    if include_official:
        for name,stats in official_audit.items():
            stats['in_window']=sum(r['publisher']==name for r in unique)
        audit['official_feeds']=official_audit
    audit['private_feeds']=feed_stats
    return (unique, errors, audit) if include_audit else (unique, errors)


def generate(row,lang):
    if lang != 'en':
        raise ValueError('Editorial agent produces the English master only')
    index=row.get('_evidence_index') or build_evidence_index([row])
    found=row.get('_semantic_passages') or search_evidence_index(index,row['title'][:300],row['id'],limit=6)
    record=editorial_draft(row,found,MODEL,ask)
    return ensure_language(record,lang,translate)


def translate(prompt, lines):
    return ask({'model':MODEL,'max_tokens':2200,'temperature':0,'system':prompt,
                'messages':[{'role':'user','content':json.dumps(lines,ensure_ascii=False)}]})


requests = Requests(ROOT/'data'/'model-cache', 0)


def ask(payload):
    if payload['model'] == 'claude-haiku-5-5':
        payload = {k:v for k,v in payload.items() if k not in ('temperature','top_p','top_k')}
        payload['thinking'] = {'type':'disabled'}
    return requests.send(payload, _transport)


def _transport(payload):
    key=os.environ.get('ANTHROPIC_API_KEY')
    if not key: raise ValueError('ANTHROPIC_API_KEY missing')
    req=urllib.request.Request('https://api.anthropic.com/v1/messages',data=json.dumps(payload).encode(),
        headers={'x-api-key':key,'anthropic-version':'2023-06-01','content-type':'application/json'})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args): return None
    with urllib.request.build_opener(NoRedirect).open(req,timeout=90) as f: result=json.load(f)
    if result.get('stop_reason') != 'end_turn': raise ValueError('Incomplete model response')
    raw=''.join(block['text'] for block in result['content'] if block.get('type')=='text').strip()
    if not raw: raise ValueError('Missing response text')
    raw=re.sub(r'^```(?:json)?\s*|\s*```$', '', raw, flags=re.I)
    return raw, result['usage']



def category(row):
    text = row['title'].casefold()
    hints={'sports':'Sports','business':'Economy','entertainment':'Entertainment','lifestyle':'Lifestyle'}
    if row.get('feed_category') in hints:
        return hints[row['feed_category']]
    categories = {
        'Technology': ('technology','tech','ai','software','तंत्रज्ञान','तकनीक'),
        'Health': ('health','hospital','आरोग्य','रुग्णालय','स्वास्थ्य'),
        'Education': ('education','school','student','शिक्षण','विद्यार्थी','विद्यालय'),
        'Environment': ('climate','environment','drought','पर्यावरण','दुष्काळ','जलसंधारण'),
        'Economy': ('economy','trade','industry','कृषी','शेतकरी','उद्योग','व्यापार'),
        'Sports': ('sport','sports','cricket','football','swimming','खेळ','क्रीडा','क्रिकेट','फुटबॉल'),
    }
    for name, words in categories.items():
        if any(matching(text,word) for word in words): return name
    return hints.get(row.get('feed_category'),'World' if row['region']=='International' else 'General')


def fetch_image(row):
    from PIL import Image, ImageOps
    url = row['photo']
    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.hostname not in ({'mahasamvad.in', 'www.mahasamvad.in', 'global.unitednations.entermediadb.net'} | private_feeds.IMAGE_HOSTS):
        return ''
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args): return None
    if parts.hostname in private_feeds.IMAGE_HOSTS:
        try:
            if not private_feeds.allowed(url): return ''
        except (OSError,ValueError): return ''
    request = urllib.request.Request(url, headers={'User-Agent':'JarAI student project/1.0'})
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=20) as response:
            image = ImageOps.exif_transpose(Image.open(BytesIO(response.read(8_000_000))))
            image.thumbnail((1000, 800))
            output = BytesIO()
            image.convert('RGB').save(output, 'JPEG', quality=82)
        return 'data:image/jpeg;base64,' + base64.b64encode(output.getvalue()).decode()
    except (OSError, ValueError):
        return ''


def passed(row,lang):
    en=row['editions'].get('en',{})
    return bool(en.get('fact_check',{}).get('all_supported') and
                en.get('review',{}).get('passed') and
                row['editions'].get(lang,{}).get('review',{}).get('passed'))


def printable(row,lang):
    return passed(row,lang) and (not row.get('reserve_only') or lang in row.get('replaces',{}))


def render(rows, language, folder, require_review=False, groups=None):
    esc=html.escape
    cards=[]
    included=[]
    for row in rows:
        record=row['editions'].get(language)
        if not record or (require_review and not record.get('review',{}).get('passed')): continue
        if require_review and not printable(row,language): continue
        if 'review' in record and not record['review'].get('passed'): continue
        d=record['draft']
        if not matches(d,language):
            raise ValueError('Wrong language in '+language+' edition')
        evidence={e['id']:e for e in record['evidence']}
        details=''.join('<li><b>'+esc(k)+'</b> '+esc(v['passage'])+'</li>' for k,v in evidence.items())
        claims=''.join('<p>'+ ' '.join(esc(s['text'])+' <sup>['+esc(', '.join(s['evidence']))+']</sup>' for s in group)+'</p>' for group in paragraphs(d['sentences']))
        photo = row.get('image_data', '')
        image = '<img src="'+photo+'" alt="Source image"><small>Image via '+esc(row['publisher'])+' · rights unverified</small>' if photo else ''
        included.append(row)
        cards.append('<article><small>'+esc(row['category'])+' · '+esc(row['region'])+' · '+esc(row['publisher'])+' · '+esc(row['date'])+'</small>'
                     '<h2>'+esc(d['headline']['text'])+'</h2><sup>['+esc(', '.join(d['headline']['evidence']))+']</sup>'+image+'<div class="copy">'+claims+'</div><a href="'+esc(row['source'],quote=True)+'">Source ↗</a>'
                     '<details><summary>Evidence</summary><ul>'+details+'</ul></details>'
                     +(('<p><a href="'+esc(row['photo'],quote=True)+'">Source photo ↗</a></p>') if row['photo'] else '')+'</article>')
    if not cards: return False
    from newspaper_layout import print_edition
    pdfpath=folder/(language+'.pdf')
    count=print_edition(cards,included,LANG[language],language,folder,groups)
    import fitz
    with fitz.open(pdfpath) as pdf:
        if len(pdf)!=count:
            raise ValueError('Unexpected PDF page count')
        for p in pdf:
            if abs(p.rect.width-350*72/25.4)>1 or abs(p.rect.height-550*72/25.4)>1:
                raise ValueError('Incorrect page size')
        links={link.get('uri') for p in pdf for link in p.get_links()}
        if not all(row['source'] in links for row in included):
            raise ValueError('Missing source link in PDF')
    return True


def make_master():
    return MasterOrchestrator(
        generate=lambda story: generate(story, 'en'),
        review=lambda story, lang, record, english: review(story, lang, record, english, ask, MODEL),
        translate=lambda english, lang: translate_edition(english,lang,translate),
        retranslate=lambda english,lang: translate_edition(english,lang,
            lambda prompt,lines: translate(prompt+' Rebuild from the English master using simple, literal phrasing. Preserve every qualifier, attribution, date and quantity. Use native script for names in Hindi and Marathi.',lines)),
        correct=lambda row,record,lang,english,issues,n: correct(row,record,lang,english,issues,n,ask,MODEL),
        fact_check=lambda story, english: check_facts(story,english,
            story.get('_comparison',[]),ask,MODEL))


def prepare(row, languages, errors):
    make_master().process(row, languages)


def shared_rows(report,languages):
    rows={r['id']:r for r in report['stories']}
    selected=[]
    gaps=[]
    blocked={}
    for key in report['english_master']:
        row=rows[key]
        missing=[lang for lang in languages if not passed(row,lang)]
        if missing:
            blocked[key]=missing
            gaps.append(len(selected))
            selected.append(None)
        else:
            selected.append(row)
    for key in report.get('translation_reserve',[]):
        if not gaps:
            break
        row=rows[key]
        if all(passed(row,l) for l in languages):
            pos=gaps.pop(0)
            row['replaces']={l:report['english_master'][pos] for l in languages}
            selected[pos]=row
    result=[r for r in selected if r is not None]
    report['parity']={'story_ids':[r['id'] for r in result],'blocked':blocked,
                      'unfilled':[report['english_master'][i] for i in gaps]}
    return result


def publish_shared(report,folder,languages):
    import fitz
    languages=list(dict.fromkeys(languages))
    selected=shared_rows(report,languages)
    report['pages']={}
    report['included']={}
    indexes={r['id']:i for i,r in enumerate(selected)}
    groups=None
    # Every extra pass splits at least one desk. All editions must fit the
    # same stories on each sheet, while still measuring their own type sizes.
    while True:
        plans=[]
        for lang in languages:
            if not render(selected,lang,folder,require_review=True,groups=groups):
                if selected:
                    raise ValueError('Missing edition')
                report['pages'][lang]=report['included'][lang]=0
                continue
            sheets=json.loads((folder/(lang+'-layout.json')).read_text())
            actual=[item['story_id'] for sheet in sheets for item in sheet['layout']]
            if sorted(actual)!=sorted(report['parity']['story_ids']):
                raise ValueError('Printed story IDs differ from shared edition')
            plans.append([(s['desk'],[indexes[x['story_id']] for x in s['layout']]) for s in sheets])
            with fitz.open(folder/(lang+'.pdf')) as doc:
                report['pages'][lang]=len(doc)
            report['included'][lang]=len(actual)
        if not plans or all(p==plans[0] for p in plans):
            break
        largest=max(plans,key=len)
        if groups is not None and len(largest)<=len(groups):
            raise ValueError('Could not synchronize page layouts')
        groups=largest
    report['parity']['pages']=[[selected[i]['id'] for i in ids] for _,ids in plans[0]] if plans else []
    sizes=set(report['pages'].values())
    if len(sizes)!=1 or sizes!={len(report['parity']['pages'])}:
        raise ValueError('Edition page counts disagree')
    report['page_target']={'minimum':MIN_PAGES,'maximum':MAX_PAGES, 'publish_maximum':PUBLISH_MAX_PAGES,
                           'met':MIN_PAGES<=len(report['parity']['pages'])<=MAX_PAGES}


def layout_ready(report):
    """Allow up to 15 pages without changing the preferred 8–10 page layout."""
    plan = report["parity"]
    count = len(plan.get("pages", []))
    return (publishable_size(count) and not plan["unfilled"]
            and set(report.get("pages", {}).values()) == {count})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--official',action='store_true',help='Include dated institutional feeds for comparison only')
    p.add_argument('--semantic',action='store_true',help='Use local E5 and FAISS for retrieval and candidate events')
    p.add_argument('--unlimited-calls',action='store_true',help='Remove per-run request cap when spending is enabled')
    p.add_argument('--max-calls',type=int,default=240,help='Hard per-run request count including retries')
    p.add_argument('--exclude-private-sources',action='store_true',help='Skip user-selected private educational demo feeds')
    p.add_argument('--hours',type=int,default=48)
    dates=p.add_mutually_exclusive_group()
    dates.add_argument('--issue-date',type=dt.date.fromisoformat,help='Only news dated YYYY-MM-DD in India')
    p.add_argument('--snapshot',type=Path,help='Trusted local JSON array of collected source rows for a dated run')
    dates.add_argument('--today',action='store_true',help='Use current date in India; source date precision varies')
    p.add_argument('--limit',type=int,default=10,help='Target stories per edition')
    p.add_argument('--max-replacements',type=int,default=0,help='Extra ranked stories allowed, including translation reserves')
    p.add_argument('--languages',nargs='+',choices=list(LANG),default=['mr'])
    p.add_argument('--spend',action='store_true',help='Permit paid Claude requests')
    p.add_argument('--output',type=Path,default=ROOT/'data'/'runs')
    args=p.parse_args()
    india=dt.timezone(dt.timedelta(hours=5,minutes=30))
    today=dt.datetime.now(india).date()
    if args.issue_date and args.issue_date>today: p.error('Issue date cannot be in the future')
    if args.snapshot and not args.issue_date: p.error('Snapshot requires --issue-date')
    if not 0<=args.max_replacements<=100:
        p.error('max-replacements must be 0–100')
    if args.max_calls < 0:
        p.error('max-calls must be nonnegative')
    global requests
    requests = Requests(ROOT/'data'/'model-cache', (None if args.unlimited_calls else args.max_calls) if args.spend else 0)
    if not 1<=args.limit<=100 or not 1<=args.hours<=720: p.error('limit must be 1–100 and hours 1–720')
    if args.spend and not os.getenv('ANTHROPIC_API_KEY'): p.error('ANTHROPIC_API_KEY missing')
    job_id=os.getenv('JARAI_JOB_ID')
    if job_id and not re.fullmatch('[a-f0-9]{32}',job_id):
        p.error('Invalid job ID')
    folder=args.output/(job_id or dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    folder.mkdir(parents=True,exist_ok=False)
    report={'paid':args.spend,'stories':[], 'source_errors':[], 'model':MODEL, 'run_status':'incomplete'}
    try:
        progress.update("collection")
        if args.snapshot:
            raw=json.loads(args.snapshot.read_text(encoding='utf8'))
            rows,audit=process(raw,args.issue_date,args.issue_date)
            feed_warnings=[]
            if not args.official:
                rows=[r for r in rows if r['publisher'] not in official_sources.FEEDS]
            if args.exclude_private_sources:
                rows=[r for r in rows if not r.get('feed_url')]
        else:
            when=dt.datetime.combine(args.issue_date,dt.time(),tzinfo=india) if args.issue_date else None
            rows,feed_warnings,audit=collect(args.hours,now=when,today=args.today or bool(args.issue_date),include_audit=True,include_private=not args.exclude_private_sources,include_official=args.official)
        if args.today or args.issue_date:
            report['issue_date']=(args.issue_date or today).isoformat()
            if any(r['date']!=report['issue_date'] for r in rows):
                raise ValueError('Mixed dates in issue')
        # A failed feed cannot invalidate unrelated, independently reviewed stories.
        report['feed_warnings']=feed_warnings
        errors=[]
        progress.update("ranking", collected=len(rows))
        for row in rows: row['category']=category(row)
        india=dt.timezone(dt.timedelta(hours=5,minutes=30))
        references=[r for r in rows if r['publisher'] in official_sources.FEEDS]
        ranked=rank([r for r in rows if r['publisher'] not in official_sources.FEEDS], today=args.issue_date or today)
        progress.update("retrieval")
        evidence_index=build_evidence_index(ranked+references)
        index_hash=save_evidence_index(evidence_index,folder/'evidence-index.json')
        scoped={}
        info={"events":[]}
        if args.semantic and ranked:
            from semantic import build, scoped_passages
            info=build(evidence_index,folder)
            scoped=scoped_passages(folder)
            events={sid:event['event_id'] for event in info['events'] for sid in event['source_ids']}
            for row in ranked:
                row['event_id']=events[row['id']]
            report['semantic']={k:info[k] for k in ('stories','passages','candidates')}
            report['semantic']['events_file']='events.json'
        ranked,report['duplicate_reports']=unique_reports(ranked)
        ranked,report['category_coverage']=balance_selection(ranked,args.limit)
        ranking_audit=[{'id':r['id'], 'ranking':r['ranking'], 'selected':i<args.limit} for i,r in enumerate(ranked)]
        rows=ranked[:args.limit]
        links=comparison.matches(evidence_index,info['events'])
        comparisons={}
        def attach_sources(row):
            extra=comparison.candidates(row,evidence_index,links[row['id']])
            comparisons[row['id']]=extra
            row['comparison_sources']=[dict(source_id=e['source_id'],publisher=e['publisher'],
                url=e['url'],date=e['date'],match=e['match'],
                official=official_sources.official(e['publisher'],e['url']))
                for e in {p['source_id']:p for p in extra}.values()]
        for row in rows:
            attach_sources(row)
        def update_counts():
            report['collected']=len(rows)
            report['comparison']={'reference_articles':len(references),
                'with_candidates':sum(bool(r['comparison_sources']) for r in rows),
                'with_official_candidates':sum(any(c['official'] for c in r['comparison_sources']) for r in rows)}
        update_counts()
        progress.update("selection","complete",selected=len(rows))
        report.update({'ranking':ranking_audit,'evidence_index':{'file':'evidence-index.json','sha256':index_hash,'version':evidence_index['version']},'collected':len(rows),'preprocessing':audit,'source_errors':errors,'model':MODEL,'paid':args.spend,'stories':rows})
        for row in rows:
            row['editions']={}
        if args.spend:
            def english(row):
                row['image_data'] = fetch_image(row) if row['photo'] else ''
                try:
                    row['_evidence_index']={'version':evidence_index['version'],'stories':{row['id']:evidence_index['stories'][row['id']]}}
                    row['_comparison']=comparisons[row['id']]
                    row['_semantic_passages']=scoped.get(row['id'])
                    prepare(row, ['en'], errors)
                finally:
                    for key in ('_evidence_index','_comparison','_semantic_passages'):
                        row.pop(key,None)

            def process_one(fn, row):
                try:
                    fn(row)
                except CallLimit:
                    return 'Request limit reached'
                except (OSError,ValueError,KeyError,TypeError,IndexError) as exc:
                    return f"{row['id']} processing: {type(exc).__name__}"

            def checkpoint():
                if os.environ.get("GITHUB_ACTIONS") == "true":
                    print("Checkpoint", {"calls": requests.calls, "cached": requests.hits,
                          "English approved": sum(passed(r, "en") for r in rows),
                          "all languages approved": sum(all(passed(r, lang) for lang in args.languages)
                                                        for r in rows)}, flush=True)
                progress.update("checkpoint","saved",sent=requests.calls,reused=requests.hits)
                report['requests']=dict(sent=requests.calls, reused=requests.hits, limit=requests.maximum)
                (folder/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))

            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                for start in range(0,len(rows),3):
                    results=list(pool.map(lambda r: process_one(english,r),rows[start:start+3]))
                    errors.extend(e for e in results if e)
                    checkpoint()
                    if 'Request limit reached' in results: break
            master=make_master()
            targets=list(dict.fromkeys(lang for lang in args.languages if lang!='en'))
            approved=[r for r in rows if passed(r,'en')]
            missing=[r['id'] for r in rows if not passed(r,'en')]
            reserve=[]
            replacements=report['replacements']=[]
            used={r.get('event_id',r['id']) for r in rows}
            for pos in range(len(rows),len(ranked)):
                if len(replacements)>=args.max_replacements or 'Request limit reached' in errors:
                    break
                if not missing and (not targets or len(reserve)>=min(2,args.limit)):
                    break
                # Leave room for at least one translation and review per target.
                minimum=3+2*len(targets)*(len(approved)+len(reserve)+1)
                if requests.maximum is not None and requests.maximum-requests.calls < minimum:
                    report['replacement_stop']='translation_budget'
                    break
                row=ranked[pos]
                event=row.get('event_id',row['id'])
                if event in used:
                    continue
                used.add(event)
                rank_entry=ranking_audit[pos]
                rank_entry['selected']=True
                row['editions']={}
                row['reserve_only']=not missing
                attach_sources(row)
                rows.append(row)
                update_counts()
                attempt={'id':row['id'],'for':missing[0] if missing else 'translation_reserve'}
                replacements.append(attempt)
                error=process_one(english,row)
                if error: errors.append(error)
                attempt['approved']=passed(row,'en')
                if attempt['approved']:
                    if missing:
                        missing.pop(0)
                        approved.append(row)
                    else:
                        reserve.append(row)
                checkpoint()
            for row in rows:
                if not passed(row,'en'):
                    for lang in targets:
                        master.mark(row,'translation','blocked',lang,'English checks')
            report['english_master']=[r['id'] for r in approved]
            report['translation_reserve']=[r['id'] for r in reserve]
            # The full master and reserves are frozen before any translation calls.
            checkpoint()
            if targets and 'Request limit reached' not in errors:
                gaps=0
                for row in approved+reserve:
                    if row.get('reserve_only') and not gaps:
                        break
                    error=process_one(lambda r: master.translate_reviewed(r,targets),row)
                    if error: errors.append(error)
                    ready=all(passed(row,lang) for lang in targets)
                    if row.get('reserve_only'):
                        gaps-=int(ready)
                    elif not ready:
                        gaps+=1
                    checkpoint()
                    if error=='Request limit reached': break

        report['requests'] = dict(sent=requests.calls, reused=requests.hits, limit=requests.maximum)
        (folder/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        if args.spend:
            progress.update("layout")
            publish_shared(report,folder,args.languages)
            (folder/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        print(json.dumps({'folder':str(folder),'stories':len(rows),'drafts':sum(len(r['editions']) for r in rows),'errors':errors},ensure_ascii=False))
        report['run_status']='incomplete' if not rows or errors or (args.spend and not layout_ready(report)) else ('complete' if args.spend else 'collection_complete')

    except BaseException as exc:
        report['fatal_error']=type(exc).__name__
        raise
    finally:
        report['requests'] = dict(sent=requests.calls, reused=requests.hits, limit=requests.maximum)
        (folder/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        write_note(folder, report)
        progress.update("finished",report["run_status"],sent=requests.calls,reused=requests.hits,pages=report.get("pages",{}))
    if report['run_status']=='incomplete':
        sys.exit(1)


if __name__=='__main__': main()
