"""Coordinate a story's editorial stages and keep an auditable status trail."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone


class MasterOrchestrator:
    def __init__(self, generate, review, translate, max_workers=3, fact_check=None):
        self.generate = generate
        self.review = review
        self.translate = translate
        self.max_workers = max_workers
        self.fact_check = fact_check

    @staticmethod
    def mark(row, stage, status, language=None, detail=None):
        entry = {'stage':stage, 'status':status,
                 'time':datetime.now(timezone.utc).isoformat()}
        if language is not None: entry['language'] = language
        if detail is not None: entry['detail'] = detail
        row.setdefault('stage_history', []).append(entry)

    def process(self, row, languages):
        # A partial result remains in row if any provider fails or the budget ends.
        row.setdefault('editions', {})
        self.mark(row, 'english_draft', 'started', 'en')
        try:
            english = self.generate(row)
            row['editions']['en'] = english
            self.mark(row, 'english_draft', 'complete', 'en')
            if self.fact_check:
                self.mark(row, 'fact_check', 'started', 'en')
                english['fact_check'] = self.fact_check(row, english)
                self.mark(row, 'fact_check', 'source_supported' if english['fact_check']['all_supported'] else 'needs_review', 'en')
                if not english['fact_check']['all_supported']:
                    for lang in dict.fromkeys(languages):
                        if lang != 'en': self.mark(row, 'translation', 'blocked', lang, 'Fact check')
                    return
            self.mark(row, 'review', 'started', 'en')
            english['review'] = self.review(row, 'en', english, english)
            passed = english['review']['passed']
            self.mark(row, 'review', 'passed' if passed else 'needs_review', 'en')
        except Exception as exc:
            self.mark(row, 'english_draft_or_review', 'failed', 'en', type(exc).__name__)
            raise
        if not passed:
            for lang in dict.fromkeys(languages):
                if lang != 'en': self.mark(row, 'translation', 'blocked', lang, 'English review')
            return

        self.translate_reviewed(row, languages)

    def translate_reviewed(self, row, languages):
        english = row['editions']['en']
        if not english.get('review', {}).get('passed') or (
                self.fact_check and not english.get('fact_check', {}).get('all_supported')):
            raise ValueError('English master has not passed checks')

        def run(lang):
            record = self.translate(english, lang)
            record['review'] = self.review(row, lang, record, english)
            return record

        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            tasks = {}
            for lang in dict.fromkeys(languages):
                if lang != 'en':
                    self.mark(row, 'translation_and_review', 'started', lang)
                    tasks[pool.submit(run, lang)] = lang
            errors = []
            for task in as_completed(tasks):
                lang = tasks[task]
                try:
                    record = task.result()
                    row['editions'][lang] = record
                    self.mark(row, 'translation_and_review',
                              'passed' if record['review']['passed'] else 'needs_review', lang)
                except Exception as exc:
                    self.mark(row, 'translation_and_review', 'failed', lang, type(exc).__name__)
                    errors.append(exc)
        if errors:
            # Other tasks may already have completed. Keep their results before failing.
            raise errors[0]
