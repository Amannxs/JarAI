"""Audit saved print output offline, including partial runs. Never calls Claude."""
import argparse
import json
from pathlib import Path

import fitz


def audit(folder):
    report = json.loads((folder / 'manifest.json').read_text())
    plan = report['parity']['pages']
    rows = {row['id']: row for row in report['stories']}
    ids = [key for page in plan for key in page]
    issues = []
    if not ids or len(set(ids)) != len(ids) or sorted(ids) != sorted(report['parity']['story_ids']):
        issues.append('Empty, duplicated or missing stories')
    if report['parity']['unfilled']:
        issues.append('Unfilled translations')
    counts = {}
    for lang in ('en', 'hi', 'mr', 'hinglish'):
        layout = json.loads((folder / f'{lang}-layout.json').read_text())
        if [[item['story_id'] for item in sheet['layout']] for sheet in layout] != plan:
            issues.append(f'{lang} layout differs from shared plan')
        with fitz.open(folder / f'{lang}.pdf') as pdf:
            counts[lang] = len(pdf)
            if len(pdf) != len(plan):
                issues.append(f'{lang} page count mismatch')
            for n, (page, group) in enumerate(zip(pdf, plan), 1):
                links = {link.get('uri') for link in page.get_links()}
                if any(rows[key]['source'] not in links for key in group):
                    issues.append(f'{lang} page {n} missing source link')
                expected = sum(bool(rows[key].get('image_data')) for key in group)
                if len(page.get_image_info()) < expected:
                    issues.append(f'{lang} page {n} missing images')
                if not page.get_text().strip() or not group:
                    issues.append(f'{lang} page {n} empty')
    return dict(status=report['run_status'], pages=counts, stories=len(ids),
                with_photos=sum(bool(rows[key].get('image_data')) for key in ids),
                issues=issues)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    result = audit(parser.parse_args().folder)
    print(json.dumps(result, indent=2))
    raise SystemExit(bool(result['issues']))
