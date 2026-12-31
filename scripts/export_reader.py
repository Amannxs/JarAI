"""Build a static issue with only the completed reader's public fields."""
import argparse
import base64
import json
from datetime import date
from pathlib import Path
from shutil import copyfile

from api.main import LANGS, JPEG, article, read_run
from scripts.check_editions import audit
from app.edition_plan import publishable_size


def export(folder, destination):
    summary, pages, rows = read_run(folder, (folder / 'manifest.json').stat().st_mtime_ns)
    if not publishable_size(len(pages)):
        raise ValueError("Public edition must have 8 to 15 pages")
    if len(summary.dates) != 1 or audit(folder)['issues']:
        raise ValueError('Expected one day with consistent print editions')
    issue = date.fromisoformat(summary.dates[0]).isoformat()
    output = destination / issue
    output.mkdir(parents=True, exist_ok=True)
    for lang in LANGS:
        edition = dict(language=lang, dates=[issue], pages=[], pdf_url=f'./{issue}/{lang}.pdf')
        for n, keys in enumerate(pages, 1):
            stories = []
            for key in keys:
                row = rows[key]
                item = article(row, lang, folder.name).model_dump(include={
                    'id', 'headline', 'category', 'publisher', 'source', 'date', 'paragraphs', 'image_url'})
                if item['image_url']:
                    if lang == 'en':
                        image = base64.b64decode(row['image_data'][len(JPEG):], validate=True)
                        (output / f'{key}.jpg').write_bytes(image)
                    item['image_url'] = f'./{issue}/{key}.jpg'
                stories.append(item)
            edition['pages'].append(dict(number=n, stories=stories))
        (output / f'{lang}.json').write_text(json.dumps(edition, ensure_ascii=False), encoding='utf8')
        copyfile(folder / f'{lang}.pdf', output / f'{lang}.pdf')
    from scripts.index_issues import rebuild
    issue = rebuild(destination)[0]
    reader = Path(__file__).resolve().parents[1] / 'reader'
    html = (reader / 'index.html').read_text().replace('<html lang="en">', f'<html lang="en" data-issue="{issue}">')
    html = html.replace('<script src="./sample.js"></script>', '').replace('src="./reader.js"', f'src="./reader.js?v={issue}"')
    (destination / 'index.html').write_text(html)
    for name in ('reader.js', 'paper.css'):
        copyfile(reader / name, destination / name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    export(args.folder, args.destination)
