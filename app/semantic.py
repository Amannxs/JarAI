"""Local E5 retrieval and tentative same-day event groups for a JarAI snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'data/e5'
REVISION = '614241f622f53c4eeff9890bdc4f31cfecc418b3'
WEIGHTS = 'model_qint8_avx512_vnni.onnx'
FILES = {
    'tokenizer.json': '0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39',
    WEIGHTS: 'dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88',
}


def setup():
    from urllib.request import urlretrieve
    MODEL.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        target = MODEL / name
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
            continue
        remote = 'onnx/' + name if name == WEIGHTS else name
        tmp = target.with_suffix('.partial')
        urlretrieve(f'https://huggingface.co/intfloat/multilingual-e5-small/resolve/{REVISION}/{remote}', tmp)
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Incorrect download for {name}')
        tmp.replace(target)


class Encoder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        ort.disable_telemetry_events()
        self.tokenizer = Tokenizer.from_file(str(MODEL/'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding(pad_id=1, pad_token='<pad>')
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(MODEL/WEIGHTS), options, providers=['CPUExecutionProvider'])

    def encode(self, texts, prefix='passage: '):
        import numpy as np
        import faiss
        vectors = np.empty((len(texts),384),dtype='float32')
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        for start in range(0,len(order),12):
            ids = order[start:start+12]
            batch = self.tokenizer.encode_batch([prefix + texts[i] for i in ids])
            tokens = np.array([x.ids for x in batch],dtype='int64')
            mask = np.array([x.attention_mask for x in batch],dtype='int64')
            values = {'input_ids':tokens,'attention_mask':mask,'token_type_ids':np.zeros_like(tokens)}
            hidden = self.session.run(None,{k.name:values[k.name] for k in self.session.get_inputs()})[0]
            vectors[ids] = (hidden*mask[:,:,None].astype('float32')).sum(1)/mask.sum(1)[:,None]
        faiss.normalize_L2(vectors)
        return vectors


def build(snapshot, folder):
    import faiss
    faiss.omp_set_num_threads(2)
    folder.mkdir(parents=True,exist_ok=True)
    entries = []
    for sid,story in sorted(snapshot['stories'].items()):
        for pos,text in enumerate(dict.fromkeys(story['fragments'])):
            entries.append(dict(source_id=sid, position=pos, passage=text, date=story['date'],
                                url=story['source'], publisher=story['publisher'],
                                id=hashlib.sha256((sid+'\0'+text).encode()).hexdigest()[:16]))
    if not entries:
        raise ValueError('Empty evidence snapshot')
    vectors = Encoder().encode([e['passage'] for e in entries])
    index = faiss.IndexFlatIP(384)
    index.add(vectors)
    faiss.write_index(index,str(folder/'passages.faiss'))
    (folder/'passages.json').write_text(json.dumps(dict(revision=REVISION,entries=entries),ensure_ascii=False))
    return group(entries, vectors, folder)


def scoped_passages(folder):
    """Rank each source's own passages against its indexed headline."""
    import faiss
    entries = json.loads((folder/'passages.json').read_text())['entries']
    index = faiss.read_index(str(folder/'passages.faiss'))
    vectors = index.reconstruct_n(0,len(entries))
    result = {}
    for i,item in enumerate(entries):
        if item['position']==0:
            title = vectors[i]
        score = round(float(title @ vectors[i]),6)
        result.setdefault(item['source_id'],[]).append(dict(item,score=score))
    return {sid:sorted(items,key=lambda e:-e['score'])[:6] for sid,items in result.items()}


def query(folder, text, limit=6):
    import faiss
    if not text.strip() or not 1 <= limit <= 20:
        raise ValueError('Expected non-empty search and limit 1 to 20')
    metadata = json.loads((folder/'passages.json').read_text())
    index = faiss.read_index(str(folder/'passages.faiss'))
    if metadata['revision'] != REVISION or len(metadata['entries']) != index.ntotal:
        raise ValueError('Index and metadata mismatch')
    scores, indices = index.search(Encoder().encode([text], 'query: '), min(limit,index.ntotal))
    return [dict(metadata['entries'][i],score=round(float(score),5))
            for score,i in zip(scores[0],indices[0])]


# Initial aliases for common beats. Unrecognised names still require review.
PLACES = {
    'mumbai': ('mumbai','मुंबई','मुंबईत'),
    'pune': ('pune','पुणे','पुण्यात'),
    'delhi': ('delhi','दिल्ली','दिल्लीत'),
    'nagpur': ('nagpur','नागपूर','नागपुर'),
    'maharashtra': ('maharashtra','महाराष्ट्र','महाराष्ट्रात'),
    'gujarat': ('gujarat','गुजरात'),
}


def signals(text):
    text = unicodedata.normalize('NFC',text).casefold()
    text = ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    words = set(''.join(c if unicodedata.category(c)[0] in 'LMN' else ' ' for c in text).split())
    places = {name for name,forms in PLACES.items() if words.intersection(forms)}
    numbers = set(re.findall(r'\d+(?:\.\d+)?',text))
    return places, numbers, {w for w in words if len(w)>=4}


def compatible(a,b,score,body_score):
    if a['date'] != b['date'] or not a['date']:
        return False
    pa,na,wa = signals(a['passage'])
    pb,nb,wb = signals(b['passage'])
    if (pa and pb and pa!=pb) or (na and nb and na!=nb):
        return False
    return score>=0.95 or (score>=0.90 and (body_score>=0.92 or (body_score>=0.89 and bool(pa & pb or na & nb or len(wa & wb)>=2))))


def group(entries, vectors, folder):
    import faiss
    heads = [i for i,e in enumerate(entries) if e['position']==0]
    titles = vectors[heads]
    idx = faiss.IndexFlatIP(titles.shape[1])
    idx.add(titles)
    scores,neighbors = idx.search(titles,min(20,len(heads)))
    edges = {}
    for row,i in enumerate(heads):
        for s,k in zip(scores[row],neighbors[row]):
            j = heads[k]
            if i>=j or s<0.90 or entries[i]['publisher']==entries[j]['publisher']:
                continue
            body = 0.
            if all(t+1<len(entries) and entries[t+1]['position']==1 for t in (i,j)):
                body = float(vectors[i+1]@vectors[j+1])
            if compatible(entries[i],entries[j],s,body):
                edges[i,j] = float(s)

    # Require a direct match for every pair to avoid chaining unrelated reports.
    members = {i:{i} for i in heads}
    for i,j in sorted(edges,key=edges.get,reverse=True):
        if all(tuple(sorted((a,b))) in edges for a in members[i] for b in members[j]):
            combined = members[i] | members[j]
            for n in combined:
                members[n] = combined
    events = []
    for i in heads:
        if i!=min(members[i]):
            continue
        ids = [entries[n]['source_id'] for n in sorted(members[i])]
        events.append({'event_id':hashlib.sha256('|'.join(ids).encode()).hexdigest()[:16],
                       'source_ids':ids,'status':'candidate' if len(ids)>1 else 'single'})
    result = dict(stories=len(heads),passages=len(entries),events=events,
                  candidates=sum(len(e['source_ids'])>1 for e in events),
                  pairs=[dict(left=entries[i]['source_id'],right=entries[j]['source_id'],
                              similarity=round(s,5)) for (i,j),s in edges.items()])
    (folder/'events.json').write_text(json.dumps(result,indent=2))
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder',type=Path,default=ROOT/'data/semantic')
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--setup',action='store_true')
    action.add_argument('--build',type=Path)
    action.add_argument('--query')
    args = parser.parse_args()
    if args.setup:
        setup()
    elif args.build:
        result = build(json.loads(args.build.read_text()),args.folder)
        print({k:result[k] for k in ('stories','passages','candidates')})
    else:
        print(json.dumps(query(args.folder,args.query),ensure_ascii=False,indent=2))
