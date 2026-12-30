import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import pipeline
from scripts.index_issues import rebuild


class IssueDates(TestCase):
    def test_late_issue_only_uses_requested_day(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            snapshot = folder / 'rows.json'
            rows = [pipeline.normalize(f'Project {day}', 'A source passage with details of the project.',
                    f'https://example.org/{day}', f'2025-01-{day}', 'Test', 'National')
                    for day in (28, 29, 30)]
            snapshot.write_text(json.dumps(rows))
            with patch('sys.argv', ['pipeline', '--issue-date', '2025-01-29', '--snapshot',
                                    str(snapshot), '--output', tmp]), patch.object(pipeline, 'collect', side_effect=AssertionError):
                pipeline.main()
            report = json.loads(next(folder.glob('*/manifest.json')).read_text())
            self.assertEqual([row['date'] for row in report['stories']], ['2025-01-29'])
            self.assertEqual(report['requests']['sent'], 0)

    def test_late_issue_keeps_newest_first_and_excludes_partial(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for day in ('30', '28', '29', '31'):
                folder = root / ('2025-01-' + day)
                folder.mkdir()
                for lang in ('en','mr','hi','hinglish'):
                    (folder / (lang + '.json')).touch()
                    if day != '31' or lang != 'mr':
                        (folder / (lang + '.pdf')).touch()
            self.assertEqual(rebuild(root), ['2025-01-30','2025-01-29','2025-01-28'])
