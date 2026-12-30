"""Explainable, deterministic first-pass news ranking for editorial review."""
from collections import Counter
from datetime import date
import re
import unicodedata

# Topic signals are editorial heuristics, not verification or measures of harm.
TOPICS = {
    'public_safety': (4, ('emergency','earthquake','flood','outbreak','आपत्ती','पूर','भूकंप','महामारी','आपातकाल','बाढ़')),
    'public_services': (2, ('water','health','school','transport','पाणी','आरोग्य','शिक्षण','पानी','स्वास्थ्य','शिक्षा')),
    'policy': (2, ('policy','law','court','धोरण','कायदा','न्यायालय','नीति','कानून','अदालत')),
    'economy': (1, ('agriculture','farmers','employment','शेतकरी','कृषी','रोजगार','किसान','कृषि')),
}


def matching(text, term):
    # Avoid English substrings like law in lawful. Devanagari uses combining marks.
    if term.isascii():
        return bool(re.search(r'(?<![\w])'+re.escape(term)+r'(?![\w])',text))
    tokens=[]
    current=''
    for ch in text:
        if unicodedata.category(ch)[0] in 'LMN':
            current+=ch
        elif current:
            tokens.append(current);current=''
    if current: tokens.append(current)
    return term in tokens


def score(row, today):
    title=unicodedata.normalize('NFC',row['title']).casefold()
    age=max(0,(today-date.fromisoformat(row['date'])).days)
    freshness=max(0,3-age)
    signals=[{'name':'recency','points':freshness,'detail':f'{age} calendar days old'}]
    for name,(weight,terms) in TOPICS.items():
        hits=[term for term in terms if matching(title,term)]
        if hits: signals.append({'name':name,'points':weight,'detail':', '.join(hits)})
    # A source fragment longer than the title offers more context. No photo bonus.
    if sum(len(p) for p in row.get('fragments',[])[1:])>=200:
        signals.append({'name':'source_detail','points':1,'detail':'source text at least 200 characters'})
    words = sum(len(p.split()) for p in dict.fromkeys(row.get('fragments', [])[1:]) if p != row['title'])
    if words >= 100:
        signals.append({'name':'reporting_depth','points':2 if words >= 180 else 1,
                        'detail':f'{words} source words beyond headline'})
    return {'score':sum(s['points'] for s in signals),'signals':signals,
            'note':'Heuristic for editorial review, not verified importance'}


def rank(rows, today=None, page_size=6):
    if not rows: return []
    today = today or max(date.fromisoformat(r['date']) for r in rows)
    pending=[]
    for original in rows:
        row=dict(original)
        row['ranking']=score(row,today)
        pending.append(row)
    pending.sort(key=lambda r:(-r['ranking']['score'],r['id']))
    output=[]
    # Choose region and category diversity within each page where alternatives exist.
    while pending:
        used_region=Counter();used_category=Counter()
        for _ in range(min(page_size,len(pending))):
            best=min(pending,key=lambda r:(-r['ranking']['score']
                         + 2*used_region[r.get('region','')]
                         + 2*used_category[r.get('category','General')],
                         -r['ranking']['score'],r['id']))
            pending.remove(best)
            used_region[best.get('region','')]+=1
            used_category[best.get('category','General')]+=1
            best['ranking']['diversity_adjustment'] = -2*(used_region[best.get('region','')]-1) - 2*(used_category[best.get('category','General')]-1)
            best['ranking']['rank']=len(output)+1
            best['ranking']['page_candidate']=(len(output)//page_size)+1
            output.append(best)
    return output


def balance_selection(ranked, limit):
    """Reserve modest coverage where available, then fill by overall rank."""
    targets={'Sports':4,'Economy':4,'Technology':3,'Entertainment':2,'Lifestyle':2}
    selected=set()
    for category, desired in targets.items():
        count=min(desired,max(1,limit//12))
        selected.update(r['id'] for r in [x for x in ranked if x.get('category')==category][:count])
    for region in ('Maharashtra','National','International'):
        count=min(4,max(1,limit//8))
        selected.update(r['id'] for r in [x for x in ranked if x.get('region')==region][:count])
    # In small selections, preserve the strongest ranked reserved candidates.
    chosen=[r for r in ranked if r['id'] in selected][:limit]
    ids={r['id'] for r in chosen}
    chosen += [r for r in ranked if r['id'] not in ids][:limit-len(chosen)]
    ids={r['id'] for r in chosen}
    remaining=[r for r in ranked if r['id'] not in ids]
    audit={'available_categories':dict(Counter(r.get('category','General') for r in ranked)),
           'selected_categories':dict(Counter(r.get('category','General') for r in chosen)),
           'available_regions':dict(Counter(r.get('region','Unknown') for r in ranked)),
           'selected_regions':dict(Counter(r.get('region','Unknown') for r in chosen)),
           'note':'Coverage targets depend on available feeds and remain subject to review.'}
    return chosen+remaining,audit
