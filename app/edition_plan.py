"""Select distinct reports and distribute a shared edition across print desks."""
import re

MIN_PAGES = 8
MAX_PAGES = 10  # preferred size for planning
PUBLISH_MAX_PAGES = 15


def publishable_size(count):
    return MIN_PAGES <= count <= PUBLISH_MAX_PAGES


def unique_reports(ranked):
    """Keep the highest-ranked close match. Keep all sources in the evidence index."""
    selected, skipped, seen = [], [], []
    for row in ranked:
        title = row['title'].casefold()
        tokens = set(re.findall(r"[\w\u0900-\u097f]+", title)) - {'in','to','the','a','of','and','on','s','for'}
        numbers = re.findall(r'\d+(?:[.,]\d+)*', title)
        negative = bool(tokens & {'not','won','never','no','denies','नहीं','नाही'})
        for other, words, figures, neg in seen:
            if row['date'] != other['date'] or numbers != figures or negative != neg:
                continue
            overlap = len(tokens & words)
            event = row.get('event_id') and row['event_id'] == other.get('event_id')
            if overlap >= 5 and overlap >= (.70 if event else .85)*max(len(tokens),len(words)):
                skipped.append({'id':row['id'],'kept':other['id'],
                                'reason':'event_and_title' if event else 'near_identical_title'})
                break
        else:
            selected.append(row)
            seen.append((row,tokens,numbers,negative))
    return selected, skipped


def balanced_pages(desks):
    """Split large sections evenly, preserving order and avoiding tiny continuations."""
    total=sum(len(ids) for _,ids in desks)
    if total < 20:
        return desks
    target=min(MAX_PAGES,max(MIN_PAGES,round(total/5)),total//4)
    counts=[1]*len(desks)
    while sum(counts)<target:
        choices=[i for i,(_,ids) in enumerate(desks) if len(ids)>=3*(counts[i]+1)]
        if not choices:
            break
        i=max(choices,key=lambda i:len(desks[i][1])/counts[i])
        counts[i]+=1
    result=[]
    for (name,ids),n in zip(desks,counts):
        size,extra=divmod(len(ids),n)
        start=0
        for k in range(n):
            end=start+size+int(k<extra)
            result.append((name,ids[start:end]))
            start=end
    return result
