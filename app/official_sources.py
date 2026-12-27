"""Dated institutional RSS for comparison only. Never use the crawl date as evidence."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from weekly_collect import clean

IST = timezone(timedelta(hours=5, minutes=30))
FEEDS = {
    'RBI': 'https://www.rbi.org.in/pressreleases_rss.xml',
    'NASA': 'https://www.nasa.gov/feed/',
    'WHO': 'https://www.who.int/rss-feeds/news-english.xml',
    'PIB': 'https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3',
}
HOSTS = {
    'RBI': {'www.rbi.org.in','rbi.org.in'},
    'NASA': {'www.nasa.gov','science.nasa.gov','nasa.gov'},
    'WHO': {'www.who.int','who.int'},
    'PIB': {'www.pib.gov.in','pib.gov.in'},
    'Mahasamvad': {'www.mahasamvad.in','mahasamvad.in'},
    'UN News': {'news.un.org'},
}


def official(publisher, url):
    parts = urlsplit(url)
    return (parts.scheme=='https' and parts.netloc.lower() in HOSTS.get(publisher, set()))


def parse(raw, publisher, normalize):
    items = ET.fromstring(raw).findall('./channel/item')
    stats = Counter(items=len(items))
    rows = []
    for item in items:
        url = item.findtext('link','').strip()
        title = clean(item.findtext('title',''))
        try:
            if not official(publisher,url):
                stats['invalid_host'] += 1
                continue
            stamp = parsedate_to_datetime(item.findtext('pubDate',''))
            if stamp.tzinfo is None:
                if publisher!='RBI':
                    raise ValueError('Unknown publication timezone')
                stamp = stamp.replace(tzinfo=IST)
            if publisher=='WHO':
                date_path = re.search(r'/item/(\d{2}-\d{2}-\d{4})-',url)
                if date_path and datetime.strptime(date_path[1],'%d-%m-%Y').date()!=stamp.date():
                    stats['date_conflict'] += 1
                    continue
        except (ValueError,TypeError,OverflowError):
            stats['invalid_date'] += 1
            continue
        body = clean(re.sub(r'<[^>]+>', ' ', item.findtext('description','')))
        if not title or len(body)<31:
            stats['missing_text'] += 1
            continue
        region = 'National' if publisher in ('PIB','RBI') else 'International'
        row = normalize(title,body,url,stamp.astimezone(IST).date().isoformat(),publisher,region)
        if row:
            rows.append(row)
    return rows,dict(stats,parsed=len(rows))


def collect(get, normalize):
    def read(name):
        try:
            try:
                raw = get(FEEDS[name])
            except OSError as exc:
                if getattr(exc,'code',None) is not None:
                    raise
                raw = get(FEEDS[name])
            return parse(raw,name,normalize)
        except (OSError,ValueError,ET.ParseError,LookupError) as exc:
            return [],{'error':type(exc).__name__}
    rows, audit = [], {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for name,(items,stats) in zip(FEEDS,pool.map(read,FEEDS)):
            rows.extend(items)
            audit[name] = stats
    return rows,audit
