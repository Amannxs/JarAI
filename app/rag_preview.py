"""Render the local RAG draft using the newspaper article preview."""
import json
from pathlib import Path
from preview_generated import build

DATA = Path(__file__).resolve().parents[1] / "data"


def render(record):
    retrieved = record["retrieved"]
    ids = {item["id"]: index + 1 for index, item in enumerate(retrieved)}

    def convert(claim):
        return {"text": claim["text"], "evidence": [ids[item] for item in claim["evidence"]]}

    first = retrieved[0]
    article = {
        "notes": [item["passage"] for item in retrieved],
        "draft": {"headline": convert(record["draft"]["headline"]),
                  "sentences": [convert(item) for item in record["draft"]["sentences"]]},
        "source_url": first["url"],
        "source_date": first["date"],
    }
    return build(article)


if __name__ == "__main__":
    record = json.loads((DATA / "rag-draft.json").read_text(encoding="utf8"))
    (DATA / "rag-preview.html").write_text(render(record), encoding="utf8")
    print(DATA / "rag-preview.html")
