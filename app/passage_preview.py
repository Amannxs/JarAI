"""Render the local generated passage for editorial review."""
import json
from pathlib import Path
from preview_generated import build

DATA = Path(__file__).resolve().parents[1] / "data"
if __name__ == "__main__":
    result = json.loads((DATA / "passage.json").read_text(encoding="utf8"))
    result.update(source_url="https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2355467&reg=1&lang=9",
                  source_date="2026-12-26")
    output = DATA / "passage-preview.html"
    output.write_text(build(result), encoding="utf8")
    print(output)
