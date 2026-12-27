"""Report only counts from the team's local ZIP."""
import csv, io, sys, zipfile
from pathlib import Path

with zipfile.ZipFile(sys.argv[1]) as archive:
    training = {}
    for path in sorted(archive.namelist(),key=lambda p: 'train' not in p.lower()):
        if not path.endswith(('csv','tsv')) or '/datasets/' not in path:
            continue
        label=Path(path).stem.lower().rsplit('_',1)[0]
        with io.TextIOWrapper(archive.open(path),encoding='utf-8-sig') as stream:
            rows=csv.reader(stream,delimiter='\t' if path.endswith('tsv') else ',')
            if '/marathi/' in path:
                next(rows)
            texts=[]
            missing=0
            for row in rows:
                missing+=int(not row or any(not value.strip() for value in row))
                content=row[:1] if '/marathi/' in path else row[1:]
                texts.append(' '.join(' '.join(content).split()))
        unique=set(texts)
        overlap=len(unique & training.get(label,set()))
        if 'train' in path.lower():
            training[label]=unique
        print(Path(path).name,len(texts),missing,len(texts)-len(unique),overlap)
