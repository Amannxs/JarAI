"""Render a local preview; it is not a publication pipeline."""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def build(record):
    def claim(item, headline=False):
        text = html.escape(item["text"])
        notes = "".join("<li>" + html.escape(record["notes"][index-1]) + "</li>" for index in item["evidence"])
        return ('<details class="headline"><summary><h2>' if headline else '<details><summary>') + text + (
            '</h2><span>शीर्षकाच्या नोंदी पाहा</span></summary>' if headline else '</summary>') + '<ul>' + notes + '</ul></details>'
    headline = claim(record["draft"]["headline"], True)
    body = "".join(claim(item) for item in record["draft"]["sentences"])
    return """<!doctype html><html lang="mr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JarAI मसुदा</title><style>body{background:#eee6d4;color:#261d18;max-width:950px;margin:auto;padding:20px;font-family:Georgia,serif;line-height:1.8}header{text-align:center;border-bottom:4px double}h1{font-size:3.6rem;margin:0}.headline h2{font-size:clamp(2rem,6vw,3.3rem);line-height:1.2;margin:.5em 0}.headline span{font-size:.85rem}summary{cursor:pointer}aside{background:#f8d99e;padding:1rem}article{max-width:75ch;margin:auto}figure{margin:1.2rem 0}img{width:100%;height:auto}figcaption{font-size:.85rem}details{padding:.5rem 0}ul{background:#fffaf0;padding:1rem 2rem}</style><header><p>AI सहाय्यित · चाचणी आवृत्ती</p><h1>JarAI</h1></header><aside>संपादकीय पडताळणी बाकी. वाक्यावर क्लिक करून मसुद्यासाठी वापरलेल्या नोंदी पाहा. या नोंदी मूळ स्रोताचा अचूक उतारा नाहीत.</aside><main><article>""" + headline + """<figure><img src="pib-preview.jpg" alt="औद्योगिक सुरक्षेच्या प्रशिक्षण कार्यक्रमाचे छायाचित्र"><figcaption>छायाचित्र स्रोत: PIB · संपादकीय चाचणी; पुनर्वापराची परवानगी तपासणे बाकी.</figcaption></figure>""" + body + '<p><a href="' + html.escape(record["source_url"], quote=True) + '">PIB मूळ स्रोत</a> · ' + html.escape(record["source_date"]) + '</p></article></main></html>'


if __name__ == "__main__":
    record = json.loads((DATA / "generated.json").read_text(encoding="utf8"))
    (DATA / "generated-preview.html").write_text(build(record), encoding="utf8")
    print(DATA / "generated-preview.html")
