"""Produce an offline, always-visible sample edition."""
import base64
import csv
import html
import json
from pathlib import Path
from passage_preview import BRIEFS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
E = html.escape
REFS = {"2355355":[5], "2355549":[1,4], "2355571":[1],
        "2355507":[1], "2355629":[0,1], "2355365":[3], "2355467":[1,2,5,6]}


def photo(path, alt):
    if not path.exists():
        return ""
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f'<figure><img src="data:image/jpeg;base64,{data}" alt="{E(alt)}"><figcaption>स्रोत · PIB मुंबई · पुनर्वापर परवानगी तपासणे बाकी</figcaption></figure>'


def build():
    stories = json.loads((DATA / "editor.json").read_text(encoding="utf8"))
    with (ROOT / "reports/pilot.tsv").open(encoding="utf8") as f:
        rows = {r["prid"]: r for r in csv.DictReader(f, delimiter="\t")}
    result = json.loads((DATA / "passage.json").read_text(encoding="utf8"))

    def evidence(pid):
        fragments = stories[pid]["fragments"]
        excerpts = "".join(f'<blockquote>{E(fragments[i])}</blockquote>' for i in REFS[pid])
        url = E(stories[pid]["source"], quote=True)
        return f'<aside><b>संदर्भ · PIB मुंबई · {E(rows[pid]["date"])}</b>{excerpts}<a href="{url}">मूळ स्रोत उघडा</a></aside>'

    lead = result["draft"]
    leadbody = " ".join(E(item["text"]) for item in lead["sentences"])
    cards = [f'<article class="lead"><p class="tag">महाराष्ट्र · मुख्य बातमी</p><h2>{E(lead["headline"]["text"])}</h2>{photo(DATA / "pib-preview.jpg","औद्योगिक सुरक्षा प्रशिक्षण कार्यक्रम")}<p>{leadbody}</p>{evidence("2355467")}</article>']
    for pid, section, title, body in BRIEFS:
        pic = photo(DATA / f"{pid}.jpg", "PIB कडील संबंधित चित्र") if pid in ("2355355","2355549") else ""
        cards.append(f'<article><p class="tag">{E(section)}</p><h2>{E(title)}</h2>{pic}<p>{E(body)}</p>{evidence(pid)}</article>')
    return """<!doctype html><html lang="mr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>JarAI | संपादकीय मसुदा</title><style>
*{box-sizing:border-box}body{margin:0;background:#e8e2d7;color:#211c17;font:18px/1.8 'Noto Serif Devanagari',serif}main{max-width:1180px;margin:auto;padding:24px;background:#fffdf6}header{text-align:center;border-block:4px double #251b13}h1{font:bold clamp(52px,9vw,88px)/1 Georgia,serif;margin:.2em}header p{margin:.4em}.notice{background:#f7e4bc;padding:12px;margin:18px 0}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}article{border-top:3px solid #30231d;padding-top:14px;min-width:0}.lead{grid-column:1/-1}h2{font-size:clamp(25px,3vw,35px);line-height:1.35;margin:.2em 0}.lead h2{font-size:clamp(30px,4vw,48px)}.tag{font:bold 15px sans-serif;color:#972c25;margin:0}figure{margin:12px 0}img{display:block;max-width:100%;height:auto}figcaption{font:13px sans-serif;color:#5c5047;margin-top:5px}aside{background:#f4efe5;border-left:3px solid #aa7c50;padding:14px;margin:16px 0;font-size:15px;overflow-wrap:anywhere}blockquote{margin:10px 0}a{color:#8a241c}@media(max-width:700px){main{padding:16px}.grid{display:block}article{margin-bottom:28px}.lead{grid-column:auto}}
</style><main><header><h1>JarAI</h1><p>मराठी डिजिटल वृत्तपत्र · संपादकीय मसुदा</p></header><div class="notice">हा अप्रकाशित चाचणी मसुदा आहे. प्रत्येक बातमीखाली तिचे स्रोत उतारे दिसतात.</div><div class="grid">""" + "".join(cards) + "</div></main></html>"


if __name__ == "__main__":
    output = DATA / "readable-edition.html"
    output.write_text(build(), encoding="utf8")
    print(output)
