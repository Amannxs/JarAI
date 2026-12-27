"""Render unapproved local RAG output and its retrieved notes."""
import html
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


def render(record):
    evidence = {p["id"]: p for p in record["retrieved"]}
    def panel(item, heading=False):
        text = html.escape(item["text"])
        notes = "".join("<li>" + html.escape(evidence[i]["passage"]) + "</li>" for i in item["evidence"])
        return "<details><summary>" + ("<strong>" + text + "</strong>" if heading else text) + "</summary><ul>" + notes + "</ul></details>"
    story = panel(record["draft"]["headline"], True) + "".join(panel(s) for s in record["draft"]["sentences"])
    return '<!doctype html><html lang="mr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>JarAI RAG draft</title><style>body{max-width:750px;margin:auto;padding:2rem;font:20px/1.8 serif;background:#faf5e9}summary{cursor:pointer}aside{background:#f5ddb0;padding:1rem}</style><h1>JarAI · RAG मसुदा</h1><aside>संपादकीय पडताळणी बाकी आहे. संदर्भ आमच्या नोंदी आहेत, मूळ उतारे नाहीत.</aside>' + story + '<p><a href="https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2355467&amp;reg=1&amp;lang=9">PIB मूळ स्रोत · २६ डिसेंबर २०२६</a></p></html>'


if __name__ == "__main__":
    record = json.loads((DATA / "rag-draft.json").read_text(encoding="utf8"))
    (DATA / "rag-preview.html").write_text(render(record), encoding="utf8")
    print(DATA / "rag-preview.html")
