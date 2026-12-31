"""Create a short factual Hinglish summary from the orchestrator's local report."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def make_note(report):
    rows=report.get('stories',[])
    statuses=Counter((event.get('stage'),event.get('status')) for row in rows for event in row.get('stage_history',[]))
    editions=Counter(lang for row in rows for lang in row.get('editions',{}))
    supported=sum(bool(row.get('editions',{}).get('en',{}).get('fact_check',{}).get('all_supported')) for row in rows)
    images=sum(bool(row.get('image_data')) for row in rows)
    req=report.get('requests',{})
    audit=report.get('preprocessing',{}).get('counts',{})
    lines=['JarAI - Master Orchestrator run note',
           'Issue date: '+str(report.get('issue_date') or ', '.join(sorted({r['date'] for r in rows if r.get('date')}))),
           'Time (UTC): '+datetime.now(timezone.utc).isoformat(),
           'Mode: '+('Claude processing' if report.get('paid') else 'collection only'),
           'Flow: collection -> cleaning -> ranking -> RAG -> English draft -> source check -> review -> translation -> review -> PDF',
           f"Collected after filtering: {audit.get('accepted',len(rows))}. Duplicates removed: {audit.get('duplicates',0)}. Invalid: {audit.get('invalid',0)}.",
           f"Selected stories: {len(rows)}. Image successfully loaded: {images}.",
           f"English drafts: {editions.get('en',0)}. Source check supported all claims: {supported}."]
    if 'duplicate_reports' in report:
        lines.append(f"Similar reports skipped before drafting: {len(report['duplicate_reports'])}.")
    if 'recovery_attempts' in report:
        lines[3]='Flow: saved English master -> missing translation review -> repair -> shared PDF'
        lines.append('Recovery run. Purane drafts aur history reuse hue. Is run mein missing translations try kiye: '+
                     str(sum(map(len,report['recovery_attempts'].values()))))
        previous=report.get('recovery_history',[])
        calls=sum(run['requests']['sent'] for run in previous if run.get('attempts'))
        lines.append(f"Total recovery requests including earlier attempts: {calls+req['sent']}.")
        lines.append('Review aur blocked counts mein original run ke rejected English candidates bhi hain.')
    if 'parity' in report:
        plan=report['parity']
        lines.append(f"Sabhi editions ke liye common stories: {len(plan['story_ids'])}. "
                     f"Unfilled English slots: {len(plan['unfilled'])}.")
    if report.get('paid'):
        repaired=sum(r['editions'].get(lang,{}).get('decision')=='approve'
                     for r in rows for lang in r.get('revisions',{}))
        attempts=report.get('replacements',[])
        filled=sum(a['approved'] for a in attempts if a.get('approved') and a['for']!='translation_reserve')
        lines.append(f"Correction attempts: {statuses['correction','started']}. Revisions passed: {repaired}.")
        lines.append(f"Extra ranked stories tried: {len(attempts)}. English gaps filled: {filled}. "
                     f"Translation gaps filled: {sum(bool(r.get('replaces')) for r in rows)}.")
        if report.get('included'):
            lines.append('PDF stories: '+', '.join(f'{k}={v}' for k,v in report['included'].items()))
    if 'comparison' in report:
        coverage=report['comparison']
        lines.append(f"Additional official feed articles: {coverage['reference_articles']}. "
                     f"Selected stories with comparison candidates: {coverage['with_candidates']}. "
                     f"With official candidates: {coverage['with_official_candidates']}. "
                     "Matching alone does not verify a claim.")
    for lang in ('hi','mr','hinglish'):
        lines.append(f"{lang} drafts: {editions.get(lang,0)}. AI review pass: "+str(sum(bool(row.get('editions',{}).get(lang,{}).get('review',{}).get('passed')) for row in rows)))
    lines.append('AI reviews requiring attention: '+str(sum(
        record.get('review',{}).get('passed') is False
        for row in rows for record in row.get('editions',{}).values())))
    lines.append('Blocked translations: '+str(sum(v for (stage,state),v in statuses.items() if stage=='translation' and state=='blocked')))
    if report.get('pages') is not None:
        lines.append('PDF pages: '+', '.join(f'{lang}={pages}' for lang,pages in report['pages'].items()))
        counts = set(report['pages'].values())
        target = report.get('page_target', {})
        if target.get('met'):
            size = 'met'
        elif len(counts) == 1 and 10 < next(iter(counts)) <= target.get('publish_maximum', 15):
            size = 'extra pages allowed (11-15)'
        else:
            size = 'outside allowed range or inconsistent'
        lines.append('Page target (8-10): '+size)
    else:
        lines.append('PDFs: not generated in this run.')
    lines.append(f"Model requests sent: {req.get('sent',0)}. Cached responses reused: {req.get('reused',0)}. Request cap: {req.get('limit',0)}.")
    for warning in report.get('feed_warnings',[]):
        lines.append('Feed unavailable - '+warning)
    errors=report.get('source_errors',[])
    lines.append(f'Collection aur processing errors: {len(errors)}. Review issues ke details manifest.json mein hain.')
    if report.get('fatal_error'): lines.append('Run stopped: '+report['fatal_error'])
    lines.append('Status: '+report.get('run_status','incomplete'))
    lines.append('AI drafts hain. Human fact and language review aur source/image rights review pending hain.')
    return '\n'.join(lines)+'\n'


def write_note(folder, report):
    path=Path(folder)/'orchestrator-note.txt'
    tmp=path.with_suffix('.tmp')
    tmp.write_text(make_note(report),encoding='utf8')
    tmp.replace(path)
    return path
