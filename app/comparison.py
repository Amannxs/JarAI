"""Prepare possible cross-publisher matches without merging any source records."""
from collections import defaultdict
from hashlib import sha256
from official_sources import official
from preprocess import canonical_url, key_text


def matches(index, events=()):
    stories = index['stories']
    buckets = defaultdict(list)
    links = defaultdict(dict)
    for sid,story in stories.items():
        title = key_text(story['fragments'][0])
        if title:
            buckets[story['date'],title].append(sid)
    for kind,groups in [('semantic',(e['source_ids'] for e in events)),
                        ('exact_title',buckets.values())]:
        for group in groups:
            for sid in group:
                for other in group:
                    if other!=sid:
                        links[sid][other] = kind
    return links


def candidates(row, index, links):
    stories = index['stories']
    source = stories[row['id']]
    seen = {source['publisher'].casefold()}
    urls = {canonical_url(source['source'])}
    found = []
    def priority(sid):
        other = stories[sid]
        return (not official(other['publisher'],other['source']),links[sid]!='exact_title',sid)
    for sid in sorted(links,key=priority):
        other = stories[sid]
        publisher = other['publisher'].casefold()
        url = canonical_url(other['source'])
        if publisher in seen or url in urls or other['date']!=source['date']:
            continue
        seen.add(publisher)
        urls.add(url)
        # The alternate title and lead remain accessible across scripts even
        # when character trigrams have zero overlap with the primary headline.
        for text in list(dict.fromkeys(other['fragments']))[:2]:
            found.append(dict(source_id=sid,id=sha256((sid+'\0'+text).encode()).hexdigest()[:16],
                              passage=text,publisher=other['publisher'],date=other['date'],
                              url=other['source'],match=links[sid]))
        if len(seen)>=4:
            break
    return found
