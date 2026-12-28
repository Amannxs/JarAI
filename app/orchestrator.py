"""Coordinate a story's editorial stages and keep an auditable status trail."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import progress
from datetime import datetime, timezone
from fact_checker import FactValidationError


class MasterOrchestrator:
    def __init__(self, generate, review, translate, max_workers=3, fact_check=None, correct=None, retranslate=None):
        self.generate = generate
        self.review = review
        self.translate = translate
        self.max_workers = max_workers
        self.fact_check = fact_check
        self.correct = correct
        self.retranslate = retranslate

    @staticmethod
    def mark(row, stage, status, language=None, detail=None):
        entry = {'stage':stage, 'status':status,
                 'time':datetime.now(timezone.utc).isoformat()}
        if language is not None: entry['language'] = language
        if detail is not None: entry['detail'] = detail
        row.setdefault('stage_history', []).append(entry)
        progress.update(stage,status,language)

    def checked(self, row, lang, record, english=None):
        for attempt in range(3):
            row['editions'][lang] = record
            issues = []
            if lang == 'en' and self.fact_check:
                self.mark(row,'fact_check','started',lang)
                try:
                    fact = record['fact_check'] = self.fact_check(row,record)
                except FactValidationError as exc:
                    self.mark(row,'fact_check','failed',lang,str(exc))
                    raise
                self.mark(row,'fact_check','source_supported' if fact['all_supported'] else 'needs_review',lang)
                if not fact['all_supported']:
                    failed = [c for c in fact.get('claims',[]) if c['status']!='supported']
                    if not failed or any(c['status']=='contradicted' for c in failed):
                        record['decision']='hold'
                        return record
                    issues = [{'index':c['index'],'reason':c['reason']} for c in failed]
            if not issues:
                self.mark(row,'review','started',lang)
                verdict = record['review'] = self.review(row,lang,record,english or record)
                self.mark(row,'review','passed' if verdict['passed'] else 'needs_review',lang)
                if verdict['passed']:
                    record['decision']='approve'
                    return record
                issues = verdict.get('issues',[])
            record['decision']='hold'
            if not self.correct or not issues or attempt==2:
                return record
            self.mark(row,'correction','started',lang,attempt+1)
            try:
                revised = self.correct(row,record,lang,english,issues,attempt+1)
            except Exception as exc:
                self.mark(row,'correction','failed',lang,type(exc).__name__)
                raise
            if revised['draft']==record['draft']:
                self.mark(row,'correction','unchanged',lang)
                return record
            record['decision']='rewrite'
            row.setdefault('revisions',{}).setdefault(lang,[]).append(record)
            record = revised
            self.mark(row,'correction','recheck',lang,attempt+1)

    def process(self, row, languages):
        # A partial result remains in row if any provider fails or the budget ends.
        row.setdefault('editions', {})
        self.mark(row, 'english_draft', 'started', 'en')
        try:
            english = self.generate(row)
            row['editions']['en'] = english
            self.mark(row, 'english_draft', 'complete', 'en')
            english = self.checked(row,'en',english)
            passed = english['decision']=='approve'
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
            previous = row['editions'].get(lang)
            try:
                if previous:
                    row.setdefault('revisions',{}).setdefault(lang,[]).append(previous)
                    record = {k:v for k,v in previous.items() if k not in ('decision','review')}
                else:
                    record = self.translate(english, lang)
                result = self.checked(row,lang,record,english)
                if result['decision']=='approve' or not self.retranslate:
                    return result
            except ValueError:
                if not self.retranslate:
                    raise
                self.mark(row,'translation_validation','failed',lang)
            self.mark(row,'fresh_translation','started',lang)
            fresh = self.retranslate(english,lang)
            held = row['editions'].get(lang)
            if held:
                row.setdefault('revisions',{}).setdefault(lang,[]).append(held)
            return self.checked(row,lang,fresh,english)

        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            tasks = {}
            for lang in dict.fromkeys(languages):
                if lang != 'en' and not row['editions'].get(lang,{}).get('review',{}).get('passed'):
                    self.mark(row, 'translation_and_review', 'started', lang)
                    tasks[pool.submit(run, lang)] = lang
            errors = []
            for task in as_completed(tasks):
                lang = tasks[task]
                try:
                    record = task.result()
                    row['editions'][lang] = record
                    self.mark(row, 'translation_and_review',
                              'complete' if record['review']['passed'] else 'needs_review', lang)
                except Exception as exc:
                    self.mark(row, 'translation_and_review', 'failed', lang, type(exc).__name__)
                    errors.append(exc)
        if errors:
            # Other tasks may already have completed. Keep their results before failing.
            raise errors[0]
