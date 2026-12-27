"""Deterministic source cleanup and provenance-preserving duplicate detection."""
import html
import re
import unicodedata
from collections import Counter
from datetime import date
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def clean_text(value):
    value = unicodedata.normalize('NFC', html.unescape(value))
    return ' '.join(c for c in value.split() if c)


def canonical_url(url):
    parts = urlsplit(url)
    if parts.scheme.lower() not in ('http','https') or not parts.hostname or parts.username or parts.password:
        raise ValueError('Invalid source URL')
    query = [(k,v) for k,v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('maca','fbclid','gclid')]
    return urlunsplit((parts.scheme.lower(),parts.netloc.lower(),parts.path or '/',urlencode(sorted(query)),''))


def key_text(s):
    return ''.join(c for c in unicodedata.normalize('NFC',s).casefold()
                   if unicodedata.category(c)[0] in ('L','M','N'))


def process(rows, start, end):
    accepted=[]; rejected=[]; duplicates=[]; by_url={}; by_title={}; counts=Counter()
    for item in rows:
        row=dict(item)
        try:
            row['title']=clean_text(row['title'])
            row['fragments']=[clean_text(f) for f in row['fragments'] if isinstance(f,str) and clean_text(f)]
            row['canonical_url']=canonical_url(row['source'])
            day=date.fromisoformat(row['date'])
            if not row['title'] or not row['fragments'] or not row.get('publisher') or not row.get('id'):
                raise ValueError('missing required field')
        except (KeyError,TypeError,ValueError) as exc:
            rejected.append({'id':row.get('id'),'reason':str(exc)}); continue
        if not start <= day <= end:
            counts['outside_date_range']+=1; continue
        canonical=row['canonical_url']
        titlekey=(row['publisher'].casefold(),row['date'],key_text(row['title']))
        duplicate=by_url.get(canonical) or by_title.get(titlekey)
        if duplicate:
            duplicates.append({'id':row['id'],'source':row['source'],'duplicate_of':duplicate['id'],
                               'reason':'url' if canonical in by_url else 'same publisher, date and title'})
            continue
        # Similar headlines from independent sources are retained as possible corroboration.
        exact=key_text(row['title'])
        related=[r['id'] for r in accepted if exact and key_text(r['title'])==exact and r['publisher']!=row['publisher']]
        row['possible_related']=related
        row['quality_flags']=[]
        if not row.get('photo'): row['quality_flags'].append('no_image_url')
        if sum(len(x) for x in row['fragments'][1:])<200: row['quality_flags'].append('short_source')
        row['rights_review']='pending'
        by_url[canonical]=row;by_title[titlekey]=row;accepted.append(row)
    counts.update({'input':len(rows),'accepted':len(accepted),'duplicates':len(duplicates),'invalid':len(rejected)})
    return accepted, {'counts':dict(counts),'duplicates':duplicates,'rejected':rejected}
