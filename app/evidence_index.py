"""Local run-scoped evidence index built from collected source passages."""
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from retrieval import retrieve

VERSION = 1


def chunks(text, limit=700):
    """Keep text in source order, splitting long passages at sentence or word boundaries."""
    text = unicodedata.normalize('NFC', ' '.join(text.split()))
    parts = re.split(r'(?<=[.!?।])\s+', text)
    result=[]
    current=''
    for part in parts:
        while len(part)>limit:
            if current:
                result.append(current); current=''
            split=part.rfind(' ',0,limit+1)
            if split<1: split=limit
            result.append(part[:split].strip())
            part=part[split:].strip()
        if current and len(current)+1+len(part)>limit:
            result.append(current);current=''
        current=(current+' '+part).strip()
    if current: result.append(current)
    return result


def build(rows):
    index={}
    for row in rows:
        if row['id'] in index: raise ValueError('duplicate source ID')
        fragments=[]
        for text in row['fragments']:
            fragments.extend(chunks(text))
        index[row['id']]={'fragments':fragments,'source':row['source'],
                          'date':row['date'],'publisher':row['publisher']}
    return {'version':VERSION,'stories':index}


def save(index, path):
    data=json.dumps(index,ensure_ascii=False,sort_keys=True,indent=2)
    Path(path).write_text(data,encoding='utf8')
    return hashlib.sha256(data.encode()).hexdigest()


def search(index, query, source_id, limit=6):
    if index.get('version')!=VERSION: raise ValueError('Unsupported evidence index version')
    if not source_id or source_id not in index['stories']: raise ValueError('Unknown source ID')
    found=retrieve(index['stories'],query,source_id=source_id,limit=limit)
    if not found: raise ValueError('No matching evidence')
    return found
