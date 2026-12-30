"""User-selected RSS sources for a private student demo. No article-page scraping."""
import html
import re
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import timezone,timedelta
from email.utils import parsedate_to_datetime
from functools import lru_cache

FEEDS = [
 ('ABP Majha','Maharashtra','maharashtra','https://marathi.abplive.com/news/maharashtra/feed'),
 ('ABP Majha','Maharashtra','latest','https://marathi.abplive.com/latest-news/feed'),
 ('TV9 Marathi','Maharashtra','entertainment','https://www.tv9marathi.com/entertainment/feed'),
 ('TV9 Marathi','Maharashtra','lifestyle','https://www.tv9marathi.com/lifestyle/feed'),
 ('Lokmat','Maharashtra','sports','https://www.lokmat.com/rss/sports.xml'),
 ('BBC Hindi','National','top','https://feeds.bbci.co.uk/hindi/rss.xml'),
 ('Amar Ujala','National','national','https://www.amarujala.com/rss/national-news.xml'),
 ('Amar Ujala','National','business','https://www.amarujala.com/rss/business-news.xml'),
 ('Amar Ujala','National','sports','https://www.amarujala.com/rss/sports-news.xml'),
 ('The Hindu','National','top','https://www.thehindu.com/feeder/default.rss'),
 ('BBC','International','world','https://feeds.bbci.co.uk/news/world/rss.xml'),
]
USER_AGENT='JarAI/1.0 (academic project)'
# Explicit publisher/CDN hosts observed in these feeds. No arbitrary URLs.
IMAGE_HOSTS={'feeds.abplive.com','images.tv9marathi.com','ichef.bbci.co.uk',
             'd3pc1xvrcw35tl.cloudfront.net','th-i.thgim.com'}


def get(url, maximum=4_000_000):
    req=urllib.request.Request(url,headers={'User-Agent':USER_AGENT})
    with urllib.request.urlopen(req,timeout=18) as response:
        final=response.geturl()
        data=response.read(maximum+1)
    if len(data)>maximum: raise ValueError('response too large')
    return data,final


@lru_cache(maxsize=64)
def robots(origin):
    raw,_=get(origin+'/robots.txt',500_000)
    if raw.lstrip().lower().startswith((b'<html',b'<!doctype')): raise ValueError('robots unavailable')
    parser=urllib.robotparser.RobotFileParser()
    parser.parse(raw.decode('utf-8','replace').splitlines())
    return parser


def allowed(url):
    p=urllib.parse.urlsplit(url)
    if p.scheme!='https' or not p.hostname: return False
    return robots('https://'+p.netloc).can_fetch(USER_AGENT,url)


def image_from(item):
    candidates=[]
    for el in item.iter():
        local=el.tag.split('}')[-1].lower()
        if local in ('thumbnail','enclosure','content'):
            if el.get('url') and (local=='thumbnail' or 'image' in (el.get('type','')+el.get('medium','')).lower()):
                candidates.append(el.get('url'))
        if el.text and local in ('description','encoded'):
            text=html.unescape(el.text)
            candidates.extend(re.findall(r'<img[^>]+(?:src|data-src)=["\']([^"\']+)',text,re.I))
    for url in candidates:
        url=html.unescape(url)
        p=urllib.parse.urlsplit(url)
        if p.scheme=='https' and p.hostname in IMAGE_HOSTS: return url
    return ''


def parse(raw,publisher,region,category,feed_url,normalize):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper(): raise ValueError('unsafe XML')
    root=ET.fromstring(raw); rows=[]
    for item in root.findall('./channel/item'):
        title=item.findtext('title','').strip(); url=item.findtext('link','').strip()
        try:
            stamp=parsedate_to_datetime(item.findtext('pubDate',''))
            if stamp.tzinfo is None: stamp=stamp.replace(tzinfo=timezone(timedelta(hours=5,minutes=30)))
            date=stamp.astimezone(timezone(timedelta(hours=5,minutes=30))).date().isoformat()
        except (TypeError,ValueError,OverflowError,AttributeError): continue
        desc=html.unescape(item.findtext('description',''))
        desc=' '.join(re.sub(r'<[^>]*>',' ',desc).split())
        # Some publishers include the article itself alongside a short teaser.
        raw_body = item.findtext('{http://purl.org/rss/1.0/modules/content/}encoded', '') or ''
        body = ' '.join(re.sub(r'<[^>]*>', ' ', html.unescape(raw_body)).split())
        use_body = len(body.split()) > len(desc.split()) and len(body) > 30
        row=normalize(title,body if use_body else desc or title,url,date,publisher,region,image_from(item))
        if row:
            row.update(feed_category=category,feed_url=feed_url,content_scope='rss_content' if use_body else 'rss_description' if desc else 'headline_only',
                       reuse_status='private_demo_user_requested_rights_unverified')
            rows.append(row)
    return rows


def collect(normalize):
    from concurrent.futures import ThreadPoolExecutor
    def one(feed):
        publisher,region,category,url=feed
        try:
            if not allowed(url): raise ValueError('robots disallows feed')
            raw,final=get(url)
            if urllib.parse.urlsplit(final).netloc != urllib.parse.urlsplit(url).netloc:
                raise ValueError('feed redirected to another host')
            entries=parse(raw,publisher,region,category,url,normalize)
            return entries, {'publisher':publisher,'feed':url,'items':len(entries)}, None
        except (OSError,ValueError,ET.ParseError) as exc:
            return [],None,{'publisher':publisher,'feed':url,'error':str(exc)[:150]}
    rows=[]; stats=[]; errors=[]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for entries,stat,error in pool.map(one,FEEDS):
            rows.extend(entries)
            if stat: stats.append(stat)
            if error: errors.append(error)
    return rows,stats,errors
