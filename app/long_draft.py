"""Build a local editorial preview with sentence-level source passages."""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ESC = html.escape


def build(stories):
    story = stories["2355467"]
    fragments = story["fragments"]
    if len(fragments) < 3:
        raise ValueError("Source fragments missing")
    # Drafts written from the two selected PIB fragments for editor review.
    sentences = [
        ("नागपूरमध्ये औद्योगिक सुरक्षेबाबत दोन दिवसांचा प्रशिक्षण कार्यक्रम आयोजित करण्यात आला.", [1]),
        ("या कार्यक्रमात विविध उद्योगांमधील १०० हून अधिक सुरक्षा अधिकाऱ्यांनी सहभाग घेतला.", [2]),
        ("प्रशिक्षणाचा उद्देश औद्योगिक सुरक्षेविषयी जागरूकता वाढवणे आणि तांत्रिक क्षमता बळकट करणे हा होता.", [2]),
    ]
    cards = []
    for text, indexes in sentences:
        passages = "".join("<blockquote>" + ESC(fragments[i]) + "</blockquote>" for i in indexes)
        cards.append(f'<details><summary>{ESC(text)}</summary>{passages}<p>PIB मुंबई · {ESC(story["date"])} · <a href="{ESC(story["source"], quote=True)}">मूळ स्रोत</a></p></details>')
    return """<!doctype html><html lang="mr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JarAI संपादकीय मसुदा</title><style>body{background:#f1e9d8;color:#211c18;max-width:850px;padding:20px;margin:auto;font-family:Georgia,serif;line-height:1.8}header{text-align:center;border-bottom:4px double}h1{font-size:3rem;margin:.2em}article{padding:1rem;max-width:65ch}summary{cursor:pointer;font-size:1.16rem}details{padding:.6rem 0}blockquote{border-left:3px solid #886d49;padding-left:1rem;margin-left:0}aside{background:#f7d99c;padding:1rem}</style><header><p>AI सहाय्यित · संपादकीय चाचणी</p><h1>JarAI</h1></header><aside>हा संपादकाच्या पडताळणीसाठी मसुदा आहे. प्रकाशनास मान्यता दिलेली नाही. प्रत्येक वाक्यावर क्लिक केल्यास संदर्भ दिसेल.</aside><main><article>""" + "".join(cards) + "</article></main></html>"


if __name__ == "__main__":
    stories = json.loads((DATA / "editor.json").read_text(encoding="utf8"))
    output = DATA / "long-draft.html"
    output.write_text(build(stories), encoding="utf8")
    print(output)
