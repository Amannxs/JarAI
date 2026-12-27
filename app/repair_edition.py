"""Repair an existing run without fetching newer stories or changing its evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from language_guard import ensure_language, matches
from pipeline import render, translate, requests
from rag_writer import validate


def repair(folder, languages):
    dest = folder / 'corrected'
    dest.mkdir(exist_ok=True)
    path = dest / 'manifest.json'
    report = json.loads((path if path.exists() else folder/'manifest.json').read_text())
    rows = report['stories']
    with ThreadPoolExecutor(4) as pool:
        tasks = {}
        for row in rows:
            for lang in languages:
                record = row['editions'][lang]
                validate(record['draft'],{r['id'] for r in record['evidence']})
                if lang == 'hinglish' and row['publisher']=='Mahasamvad' and not record.get('translated_from'):
                    base = row['editions']['en']
                    if not matches(base['draft'],'en'):
                        base = ensure_language(base,'en',translate)
                        row['editions']['en'] = base
                    tasks[pool.submit(ensure_language,dict(base,translated_from='en'),lang,translate,True)] = (row,lang)
                elif not matches(record['draft'],lang):
                    tasks[pool.submit(ensure_language,record,lang,translate)] = (row,lang)
        failures = []
        for task,(row,lang) in tasks.items():
            try:
                row['editions'][lang] = task.result()
                print(row['id'],lang,'translated',flush=True)
            except (ValueError,OSError,KeyError) as exc:
                failures.append((row['id'],lang,str(exc)))
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    if failures:
        raise SystemExit(str(failures))
    for lang in languages:
        render(rows,lang,dest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--spend',action='store_true',required=True)
    args = parser.parse_args()
    requests.maximum = 64
    repair(args.folder,['en','hi','hinglish','mr'])
