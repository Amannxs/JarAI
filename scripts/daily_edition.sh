#!/bin/sh
# Run by a scheduler that supplies ANTHROPIC_API_KEY and the project dependencies.
set -eu
cd "$(dirname "$0")/.."
exec python3 app/pipeline.py --today --limit 30 --languages en hi mr hinglish --spend
