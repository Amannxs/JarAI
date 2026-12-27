#!/bin/sh
# Run by a scheduler that supplies ANTHROPIC_API_KEY and the project dependencies.
set -eu
cd "$(dirname "$0")/.."
python=python3
if [ -x .venv/bin/python ]; then python=.venv/bin/python; fi
if [ -f data/e5/model_qint8_avx512_vnni.onnx ] && [ -f data/e5/tokenizer.json ]; then
    set -- --semantic "$@"
fi
exec "$python" app/pipeline.py --today --official --limit 36 --max-replacements 6 --max-calls 288 --languages en hi mr hinglish "$@"
