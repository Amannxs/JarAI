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
    buttons, panels = [], []
    for index, item in enumerate(record["draft"]["sentences"]):
        panel_id = f"evidence-{index}"
        notes = "".join("<li>" + html.escape(record["notes"][n-1]) + "</li>" for n in item["evidence"])
        buttons.append(f'<button type="button" class="sentence" aria-expanded="false" aria-controls="{panel_id}">{html.escape(item["text"])}</button>')
        panels.append(f'<section class="evidence" id="{panel_id}" hidden><h3>संदर्भासाठी नोंदी</h3><ul>{notes}</ul></section>')
    body = '<p class="story">' + " ".join(buttons) + '</p>' + "".join(panels)
    return """<!doctype html><html lang="mr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JarAI मसुदा</title><style>body{background:#eee6d4;color:#261d18;max-width:950px;margin:auto;padding:20px;font-family:Georgia,serif;line-height:1.8}header{text-align:center;border-bottom:4px double}h1{font-size:3.6rem;margin:0}.headline h2{font-size:clamp(2rem,6vw,3.3rem);line-height:1.2;margin:.5em 0}.headline span{font-size:.85rem}summary{cursor:pointer}aside{background:#f8d99e;padding:1rem}article{max-width:75ch;margin:auto}figure{margin:1.2rem 0}img{width:100%;height:auto}figcaption{font-size:.85rem}details{padding:.5rem 0}.story{font-size:1.16rem;line-height:2}.sentence{display:inline;padding:0;border:0;background:none;color:inherit;font:inherit;text-align:left;cursor:pointer}.sentence:hover,.sentence:focus-visible{text-decoration:underline;text-decoration-color:#91673a;text-underline-offset:.2em}.sentence:focus-visible{outline:2px solid #704032}.evidence{background:#fffaf0;padding:.4rem 1rem;border-left:3px solid #91673a}.evidence[hidden]{display:none}ul{background:#fffaf0;padding:1rem 2rem}</style><header><p>AI सहाय्यित · चाचणी आवृत्ती</p><h1>JarAI</h1></header><aside>संपादकीय पडताळणी बाकी. वाक्यावर क्लिक करून मसुद्यासाठी वापरलेल्या नोंदी पाहा. या नोंदी मूळ स्रोताचा अचूक उतारा नाहीत.</aside><main><article>""" + headline + """<figure><img src="pib-preview.jpg" alt="औद्योगिक सुरक्षेच्या प्रशिक्षण कार्यक्रमाचे छायाचित्र"><figcaption>छायाचित्र स्रोत: PIB · संपादकीय चाचणी; पुनर्वापराची परवानगी तपासणे बाकी.</figcaption></figure>""" + body + '<p><a href="' + html.escape(record["source_url"], quote=True) + '">PIB मूळ स्रोत</a> · ' + html.escape(record["source_date"]) + '</p></article></main><script>document.querySelectorAll(".sentence").forEach(function(button){button.addEventListener("click",function(){var panel=document.getElementById(button.getAttribute("aria-controls"));var opening=panel.hidden;document.querySelectorAll(".evidence").forEach(function(p){p.hidden=true});document.querySelectorAll(".sentence").forEach(function(b){b.setAttribute("aria-expanded","false")});panel.hidden=!opening;button.setAttribute("aria-expanded",String(opening))})})</script></html>' 


if __name__ == "__main__":
    record = json.loads((DATA / "generated.json").read_text(encoding="utf8"))
    (DATA / "generated-preview.html").write_text(build(record), encoding="utf8")
    print(DATA / "generated-preview.html")
