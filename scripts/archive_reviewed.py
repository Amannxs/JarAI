"""Reprint only the fully reviewed intersection of a dated run, without model calls."""
import argparse
import json
from datetime import date
from pathlib import Path

from pipeline import passed, publish_shared
from run_note import write_note


def reprint(source, destination):
    data = json.loads((source / 'manifest.json').read_text())
    day = date.fromisoformat(data['issue_date']).isoformat()
    if data.get('fatal_error') or not data.get('english_master') or 'parity' not in data:
        raise ValueError('Expected a finished editorial cycle')
    langs = ['en', 'hi', 'mr', 'hinglish']
    rows = {r['id']: r for r in data['stories']}
    keys = data['parity']['story_ids']
    if not keys or len(set(keys)) != len(keys) or any(
            rows[key]['date'] != day or not all(passed(rows[key], lang) for lang in langs)
            for key in keys):
        raise ValueError('Invalid date or review status')
    out = destination / day
    out.mkdir(exist_ok=False, parents=True)
    data['archived_from'] = dict(run=source.name, status=data['run_status'],
                                 missing=data['parity']['unfilled'], master=data['english_master'])
    data['english_master'] = keys
    data['translation_reserve'] = []
    data['run_status'] = 'incomplete'
    publish_shared(data, out, langs)
    if data['page_target']['met'] and not data['parity']['unfilled']:
        data['run_status'] = 'complete'
    (out / 'manifest.json').write_text(json.dumps(data, ensure_ascii=False))
    write_note(out, data)
    print(day, data['run_status'], data['included'], data['pages'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    reprint(args.source, args.destination)
