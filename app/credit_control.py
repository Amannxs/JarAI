"""Local request reuse and a per-process cap including retries."""
import hashlib
import json
from threading import Lock
from uuid import uuid4


class CallLimit(RuntimeError):
    pass


class Requests:
    def __init__(self, directory, maximum):
        self.directory = directory
        self.maximum = maximum
        self.calls = self.hits = 0
        self.lock = Lock()

    def send(self, payload, transport):
        key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        path = self.directory / (key + '.json')
        with self.lock:
            if path.exists():
                self.hits += 1
                return path.read_text(), {'cached': True, 'input_tokens': 0, 'output_tokens': 0}
            if self.maximum is not None and self.calls >= self.maximum:
                raise CallLimit('Paid request limit reached')
            self.calls += 1
        raw, usage = transport(payload)
        # Invalid JSON must remain retryable. Cache only structurally valid responses.
        try:
            value = json.loads(raw)
            inputs = json.loads(payload['messages'][0]['content'])
            if isinstance(inputs, dict):
                if 'translation_lines' in inputs:
                    from review_agent import translation_checks
                    valid = bool(translation_checks(value,len(inputs['translation_lines'])))
                elif inputs.get('correction') is True:
                    from correction_agent import validate_revision
                    valid = bool(validate_revision(value,inputs))
                elif 'claims' in inputs and 'evidence' in inputs and 'target_language' not in inputs:
                    from fact_checker import validate_fact_result
                    valid = bool(validate_fact_result(value,len(inputs['claims']),{e['id'] for e in inputs['evidence']}))
                else:
                    from review_agent import valid_verdict
                    valid = valid_verdict(value)
            elif inputs and isinstance(inputs[0], str):
                valid = isinstance(value,list) and len(inputs)==len(value) and all(
                    isinstance(t,str) and 0 < len(t.strip()) <= 600 for t in value)
            else:
                from draft_validation import validate
                valid = bool(validate(value,{i['id'] for i in inputs}))
        except (ValueError, KeyError, TypeError, IndexError):
            valid = False
        if valid:
            self.directory.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix('.'+uuid4().hex)
            temp.write_text(raw)
            temp.replace(path)
        return raw, usage
