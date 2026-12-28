"""Translate an English master while retaining source references per claim."""
from copy import deepcopy
from language_guard import ensure_language
from draft_validation import validate


def translate_edition(english, lang, request):
    if lang not in ('hi','mr','hinglish'):
        raise ValueError('Unsupported target language')
    if not english.get('review',{}).get('passed'):
        raise ValueError('English review has not passed')
    allowed={e['id'] for e in english['evidence']}
    validate(english['draft'],allowed)
    clean={k:deepcopy(english[k]) for k in ('draft','evidence','status')}
    result=ensure_language(dict(clean,translated_from='en'),lang,request,True)
    validate(result['draft'],allowed)
    original=[english['draft']['headline'],*english['draft']['sentences']]
    output=[result['draft']['headline'],*result['draft']['sentences']]
    if len(original)!=len(output) or any(a['evidence']!=b['evidence'] for a,b in zip(original,output)):
        raise ValueError('Translation evidence alignment changed')
    result['translation_status']='pending_review'
    return result
