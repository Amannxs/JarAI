"""List dated, complete static issues, newest first, including late backfills."""
import json
from datetime import date
from pathlib import Path


def rebuild(root):
    dates = []
    for folder in root.glob('????-??-??'):
        try:
            day = date.fromisoformat(folder.name).isoformat()
        except ValueError:
            continue
        if all((folder / (lang + ext)).is_file()
               for lang in ('en', 'hi', 'mr', 'hinglish') for ext in ('.pdf', '.json')):
            dates.append(day)
    if not dates:
        raise ValueError('No four-language issues available')
    dates.sort(reverse=True)
    (root / 'archive.json').write_text(json.dumps(dates))
    return dates


if __name__ == '__main__':
    rebuild(Path.cwd())
