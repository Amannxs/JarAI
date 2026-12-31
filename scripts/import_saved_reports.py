"""Import checked historical reports without replacing existing local runs."""
import shutil
import sys
from pathlib import Path
sys.path.insert(0, '/srv/jarai')
from api.main import read_run

source = Path(sys.argv[1])
target = Path('/srv/jarai/data/runs')
target.mkdir(parents=True, exist_ok=True)
for folder in sorted(source.iterdir()):
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError('Unexpected report entry')
    manifest = folder / 'manifest.json'
    summary, _, _ = read_run(folder, manifest.stat().st_mtime_ns)
    destination = target / folder.name
    if destination.exists() or destination.is_symlink():
        print(f'Skipped {folder.name}: already exists', flush=True)
        continue
    temporary = target / ('.import-' + folder.name)
    if temporary.exists() or temporary.is_symlink():
        raise ValueError(f'Previous import is incomplete: {temporary}')
    try:
        shutil.copytree(folder, temporary, symlinks=False)
        temporary.rename(destination)
    except Exception:
        if temporary.is_dir() and not temporary.is_symlink():
            shutil.rmtree(temporary)
        raise
    print(f'Imported {folder.name}: {summary.story_count} stories, {summary.page_count} pages', flush=True)
