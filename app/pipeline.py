"""Build a source-linked draft edition from live feeds. API calls are paid."""
import argparse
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
from run_note import write_note
from editorial_agent import draft as editorial_draft, paragraphs
from fact_checker import check as check_facts
from translation_agent import translate_edition
from preprocess import process
import private_feeds
from ranking import rank
from review_agent import review
from credit_control import Requests, CallLimit
from evidence_index import build as build_evidence_index, save as save_evidence_index, search as search_evidence_index
from rag_writer import validate
from weekly_collect import clean

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'claude-haiku-4-5-20251001'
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
    if not fragments:
        return None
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


def collect(hours, now=None, today=False, include_audit=False, include_private=False):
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
    unique, audit = process(result, cutoff, day)
    audit['private_feeds']=feed_stats
    return (unique, errors, audit) if include_audit else (unique, errors)


def generate(row,lang):
    if lang != 'en':
        raise ValueError('Editorial agent produces the English master only')
    index=row.get('_evidence_index') or build_evidence_index([row])
    found=search_evidence_index(index,row['title'][:300],row['id'],limit=6)
    record=editorial_draft(row,found,MODEL,ask)
    return ensure_language(record,lang,translate)


def translate(prompt, lines):
    return ask({'model':MODEL,'max_tokens':2200,'temperature':0,'system':prompt,
                'messages':[{'role':'user','content':json.dumps(lines,ensure_ascii=False)}]})


requests = Requests(ROOT/'data'/'model-cache', 0)


def ask(payload):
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
    raw=result['content'][0]['text'].strip()
    raw=re.sub(r'^```(?:json)?\s*|\s*```$', '', raw, flags=re.I)
    return raw, result['usage']



def category(row):
    text = row['title'].casefold()
    categories = {
        'Health': ('health','hospital','आरोग्य','रुग्णालय','स्वास्थ्य'),
        'Education': ('education','school','student','शिक्षण','विद्यार्थी','विद्यालय'),
        'Environment': ('climate','environment','drought','पर्यावरण','दुष्काळ','जलसंधारण'),
        'Economy': ('economy','trade','industry','कृषी','शेतकरी','उद्योग','व्यापार'),
        'Sports': ('sport','swimming','खेळ','क्रीडा','स्पर्धा'),
    }
    for name, words in categories.items():
        if any(word in text for word in words): return name
    hints={'sports':'Sports','business':'Economy','entertainment':'Entertainment','lifestyle':'Lifestyle'}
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


def render(rows, language, folder, require_review=False):
    from playwright.sync_api import sync_playwright
    esc=html.escape
    cards=[]
    included=[]
    for row in rows:
        record=row['editions'].get(language)
        if not record or (require_review and not record.get('review',{}).get('passed')): continue
        if require_review and not row['editions'].get('en',{}).get('review',{}).get('passed'): continue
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
                     '<h2>'+esc(d['headline']['text'])+'</h2><sup>['+esc(', '.join(d['headline']['evidence']))+']</sup>'+image+claims+'<a href="'+esc(row['source'],quote=True)+'">Source ↗</a>'
                     '<details><summary>Evidence</summary><ul>'+details+'</ul></details>'
                     +(('<p><a href="'+esc(row['photo'],quote=True)+'">Source photo ↗</a></p>') if row['photo'] else '')+'</article>')
    if not cards: return False
    count = (len(cards)+5)//6
    sheets = []
    for i in range(count):
        start, end = i*len(cards)//count, (i+1)*len(cards)//count
        group = cards[start:end]
        sheets.append(f'<section><header><h1>Jar<span>AI</span></h1><b>{esc(LANG[language])} · PRIVATE STUDENT DEMO</b>'
                      f'<strong>{i+1:02} / {count:02}</strong></header>'
                      f'<main style="--rows:{(len(group)+1)//2}">'+''.join(group)+'</main>'
                      '<footer>AI-assisted draft · Editorial review pending · Source evidence in HTML</footer></section>')
    document='''<!doctype html><html lang="'''+esc(language)+'''" ><meta charset="utf-8"><style>
    @page{size:350mm 550mm;margin:15mm 10mm}
    *{box-sizing:border-box}body{margin:0;color:#191919;font:19px/1.48 'Noto Serif Devanagari',serif}
    section{width:330mm;min-height:518mm;break-after:page}section:last-child{break-after:auto}
    header,footer{border-top:4px double;padding:8px 0;font:16px sans-serif}
    header{display:flex;align-items:center;gap:25px}strong{margin-left:auto}
    h1{font:bold 64px Georgia;margin:0}span,a,small{color:#912621}
    main{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:0 20px}
    article{grid-column:span 4;border-top:2px solid;padding:14px 0;overflow-wrap:anywhere}
    article:last-child:nth-child(odd){grid-column:span 8}
    h2{font-size:1.6em;line-height:1.25;margin:8px 0}
    p{margin:8px 0}img{display:block;max-width:100%;max-height:var(--pic,225px);margin:auto}
    sup,details{font:12px sans-serif}small,a{font:14px sans-serif}
    @media print{details,sup{display:none}main{height:476mm;grid-template-rows:repeat(var(--rows),minmax(0,1fr))}}
    @media screen{section{margin:25px auto}}
    </style>'''+''.join(sheets)+'</html>'
    path=folder/(language+'.html'); path.write_text(document,encoding='utf8')
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page(); page.emulate_media(media='print'); page.set_content(document,wait_until='load'); page.evaluate('document.fonts.ready')
        page.evaluate('''() => {
            for (const a of document.querySelectorAll('article')){
                for(let size=23;size>=13;size-=0.5){
                    a.style.fontSize=size+'px'
                    a.style.setProperty('--pic',Math.max(90,220+(size-19)*23)+'px')
                    if(a.scrollHeight<=a.clientHeight) break
                }
                if(a.scrollHeight>a.clientHeight) throw Error('Article exceeds print space')
            }
        }''')
        pdfpath=folder/(language+'.pdf')
        page.pdf(path=str(pdfpath),print_background=True,prefer_css_page_size=True)
        browser.close()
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


def find_candidates(row, index):
    candidates=[]
    # Exact same headline across publishers is only a possible event match.
    for candidate in row.get('_related_ids', [])[:3]:
        if candidate not in index['stories']: continue
        try:
            candidates.extend(search_evidence_index(index, row['title'][:300], candidate, limit=2))
        except ValueError:
            continue
    return candidates


def prepare(row, languages, errors):
    master = MasterOrchestrator(
        generate=lambda story: generate(story, 'en'),
        review=lambda story, lang, record, english: review(story, lang, record, english, ask, MODEL),
        translate=lambda english, lang: translate_edition(english,lang,translate),
        fact_check=lambda story, english: check_facts(story,english,
            find_candidates(story,story.get('_all_evidence_index',{'stories':{}})),ask,MODEL))
    master.process(row, languages)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--max-calls',type=int,default=240,help='Hard per-run request count including retries')
    p.add_argument('--exclude-private-sources',action='store_true',help='Skip user-selected private educational demo feeds')
    p.add_argument('--hours',type=int,default=48)
    p.add_argument('--today',action='store_true',help='Use current date in India; source date precision varies')
    p.add_argument('--limit',type=int,default=10,help='Maximum articles per run')
    p.add_argument('--languages',nargs='+',choices=list(LANG),default=['mr'])
    p.add_argument('--spend',action='store_true',help='Permit paid Claude requests')
    p.add_argument('--output',type=Path,default=ROOT/'data'/'runs')
    args=p.parse_args()
    if args.max_calls < 0:
        p.error('max-calls must be nonnegative')
    global requests
    requests = Requests(ROOT/'data'/'model-cache', args.max_calls if args.spend else 0)
    if not 1<=args.limit<=100 or not 1<=args.hours<=720: p.error('limit must be 1–100 and hours 1–720')
    if args.spend and not os.getenv('ANTHROPIC_API_KEY'): p.error('ANTHROPIC_API_KEY missing')
    folder=args.output/dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True,exist_ok=False)
    report={'paid':args.spend,'stories':[], 'source_errors':[], 'model':MODEL, 'run_status':'incomplete'}
    try:
        rows,errors,audit=collect(args.hours,today=args.today,include_audit=True,include_private=not args.exclude_private_sources)
        for row in rows: row['category']=category(row)
        india=dt.timezone(dt.timedelta(hours=5,minutes=30))
        ranked=rank(rows, today=dt.datetime.now(india).date())
        ranking_audit=[{'id':r['id'], 'ranking':r['ranking'], 'selected':i<args.limit} for i,r in enumerate(ranked)]
        rows=ranked[:args.limit]
        evidence_index=build_evidence_index(ranked)
        index_hash=save_evidence_index(evidence_index,folder/'evidence-index.json')
        report.update({'ranking':ranking_audit,'evidence_index':{'file':'evidence-index.json','sha256':index_hash,'version':evidence_index['version']},'collected':len(rows),'preprocessing':audit,'source_errors':errors,'model':MODEL,'paid':args.spend,'stories':rows})
        for row in rows:
            row['editions']={}
        for row in rows:
            if args.spend:
                row['image_data'] = fetch_image(row) if row['photo'] else ''
                try:
                    row['_evidence_index']={'version':evidence_index['version'],'stories':{row['id']:evidence_index['stories'][row['id']]}}
                    row['_all_evidence_index']=evidence_index
                    row['_related_ids']=list(dict.fromkeys(row.get('possible_related',[]) + [r['id'] for r in ranked if row['id'] in r.get('possible_related',[])]))
                    try:
                        prepare(row, args.languages, errors)
                    finally:
                        row.pop('_evidence_index',None)
                        row.pop('_all_evidence_index',None)
                        row.pop('_related_ids',None)
                except CallLimit:
                    errors.append('Request limit reached')
                    break
                except (OSError,ValueError,KeyError,TypeError,IndexError) as exc:
                    errors.append(f"{row['id']} processing: {type(exc).__name__}")
                (folder/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        report['requests'] = dict(sent=requests.calls, reused=requests.hits, limit=requests.maximum)
        (folder/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        if args.spend:
            import fitz
            report['pages']={}
            report['included'] = {lang:sum(bool(r['editions'].get(lang,{}).get('review',{}).get('passed'))
                                           for r in rows) for lang in args.languages}
            for lang in dict.fromkeys(args.languages):
                if render(rows,lang,folder,require_review=True):
                    with fitz.open(folder/(lang+'.pdf')) as doc: report['pages'][lang]=len(doc)
                else: report['pages'][lang]=0
            report['page_target']={'minimum':5,'preferred':6,'met':all(n >= 5 for n in report['pages'].values())}
            (folder/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        print(json.dumps({'folder':str(folder),'stories':len(rows),'drafts':sum(len(r['editions']) for r in rows),'errors':errors},ensure_ascii=False))
        report['run_status']='incomplete' if not rows or errors or (args.spend and not report['page_target']['met']) else ('complete' if args.spend else 'collection_complete')

    except BaseException as exc:
        report['fatal_error']=type(exc).__name__
        raise
    finally:
        report['requests'] = dict(sent=requests.calls, reused=requests.hits, limit=requests.maximum)
        (folder/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        write_note(folder, report)
    if report['run_status']=='incomplete':
        sys.exit(1)


if __name__=='__main__': main()
