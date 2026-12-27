"""Create one offline 35 x 55 cm broadsheet demo PDF."""
import base64
import csv
import html
import json
from pathlib import Path

from playwright.sync_api import sync_playwright
from passage_preview import BRIEFS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
e = html.escape


def image(path):
    if not path.exists():
        return ""
    return '<img alt="PIB programme image" src="data:image/jpeg;base64,' + base64.b64encode(path.read_bytes()).decode() + '">'


def make_html():
    with (ROOT / "reports/pilot.tsv").open(encoding="utf8") as f:
        rows = {r["prid"]: r for r in csv.DictReader(f, delimiter="\t")}
    draft = json.loads((DATA / "passage.json").read_text(encoding="utf8"))["draft"]

    def source(pid):
        return f'https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID={pid}&amp;reg=1&amp;lang=9'

    def brief(pid, section, title, body):
        picture = image(DATA / (pid + ".jpg")) if pid in ("2355355","2355549") else ""
        return f'<article><span class="tag">{e(section)}</span><h3>{e(title)}</h3>{picture}<p>{e(body)}</p><a href="{source(pid)}">PIB मुंबई · {e(rows[pid]["date"])} ↗</a></article>'

    body = " ".join(e(item["text"]) for item in draft["sentences"])
    left = "".join(brief(*x) for x in BRIEFS[:3])
    bottom = "".join(brief(*x) for x in BRIEFS[3:])
    return """<!doctype html><html lang="mr"><meta charset="utf-8"><style>
@page{size:35cm 55cm;margin:1.5cm 1cm}
*{box-sizing:border-box}body{margin:0;color:#191815;background:white;font:13px/1.58 'Noto Serif Devanagari',serif}
.sheet{width:33cm;min-height:51.8cm;display:flex;flex-direction:column}
header{text-align:center;border-top:4px solid;border-bottom:4px double;padding:8px}h1{font:bold 72px/1 Georgia;margin:0}h1 i{color:#9b2520;font-style:normal}
.meta{display:flex;justify-content:space-between;font:12px 'Noto Sans Devanagari',sans-serif;border-bottom:1px solid;padding:8px 0}
.grid{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:14px;margin-top:18px}
.lead{grid-column:span 5;border-right:1px solid #aaa;padding-right:14px}.side{grid-column:span 3}
h2{font-size:38px;line-height:1.28;margin:4px 0 10px}.tag{font:bold 13px 'Noto Sans Devanagari',sans-serif;color:#9b2520}
img{max-width:100%;height:auto;display:block}figure{margin:0 0 10px}figcaption{font:11px 'Noto Sans Devanagari',sans-serif;color:#554c44}
.lead p{columns:3;column-gap:14px;column-rule:1px solid #ddd;text-align:left}
article{break-inside:avoid;border-top:1px solid #aaa;padding:12px 0}h3{font-size:22px;line-height:1.3;margin:4px 0}
article img{float:right;width:40%;margin:0 0 6px 10px}p{margin:0 0 7px}a{font:11px 'Noto Sans Devanagari',sans-serif;color:#83211e;overflow-wrap:anywhere}
.lower{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:14px;border-top:3px double}
.lower article{grid-column:span 2}.lower article:last-child{grid-column:span 4}
footer{margin-top:auto;border-top:2px solid;padding-top:10px;font:12px 'Noto Sans Devanagari',sans-serif}
</style><div class="sheet"><header><h1>Jar<i>AI</i></h1><div>मराठी डिजिटल वृत्तपत्र · AI सहाय्यित संपादकीय मसुदा</div></header><div class="meta"><span>रविवार, २७ डिसेंबर २०२६</span><span>अप्रकाशित नमुना · पान १</span></div><div class="grid"><div class="lead"><span class="tag">महाराष्ट्र · नागपूर</span><h2>""" + e(draft["headline"]["text"]) + '</h2><figure>' + image(DATA / "pib-preview.jpg") + '<figcaption>प्रशिक्षण कार्यक्रम · छायाचित्र स्रोत PIB मुंबई</figcaption></figure><p>' + body + '</p><a href="' + source("2355467") + '">PIB मुंबई · २६ डिसेंबर २०२६ ↗</a></div><div class="side">' + left + '</div></div><div class="lower">' + bottom + '</div><footer>संपादकीय मंजुरी बाकी · मजकूर व छायाचित्रांच्या पुनर्वापराची परवानगी तपासणे बाकी · स्रोत दुवे डिजिटल प्रतीत उपलब्ध</footer></div></html>'


if __name__ == "__main__":
    html_text = make_html()
    (DATA / "broadsheet.html").write_text(html_text, encoding="utf8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1247, "height": 1965})
        page.set_content(html_text, wait_until="networkidle")
        page.pdf(path=str(DATA / "JarAI-broadsheet.pdf"), print_background=True, prefer_css_page_size=True)
        browser.close()
    print(DATA / "JarAI-broadsheet.pdf")
