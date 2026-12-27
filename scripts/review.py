"""Make the reading sheet from saved results without calling Claude."""
from pathlib import Path
import csv,json
d=Path(__file__).resolve().parents[1]/'reports'
with (d/'pilot.tsv').open(encoding='utf8') as file:
    rows=list(csv.DictReader(file,delimiter='\t'))
models=[]
for f in sorted(d.glob('claude*.json')):
    r=json.loads(f.read_text(encoding='utf8'))
    lines=[x.split(' ',1) for x in r['text'].splitlines() if x.strip()]
    if [x[0] for x in lines]!=[x['prid'] for x in rows] or len(lines)!=10:
        raise ValueError(f'Unexpected IDs in {f}')
    models.append(dict(lines))
if len(models)!=2:
    raise ValueError('Two saved runs required')
out=['JarAI | Marathi reading test | AI drafts, unpublished',
     'Har item mein facts aur dono original drafts padho. A ya B ka order badalta hai.',
     'Har draft ke liye natural Marathi (1-5), facts sahi hain (haan/nahin), aur missing detail likho.',
     'Pehle alag score karo, phir team mein compare karo. Model names reports ki JSON files mein hain.']
for i,row in enumerate(rows):
    k=row['prid']
    out.extend(['',f"{i+1}. PIB Mumbai | {row['date']} | https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID={k}&reg=1&lang=9",row['facts'],'A. '+models[i%2][k],'B. '+models[1-i%2][k],'A ___ /5     B ___ /5     Notes __________________'])
(d/'marathi-review.txt').write_text('\n'.join(out)+'\n',encoding='utf8')
