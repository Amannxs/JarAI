"""Build a local, unapproved newspaper draft from the saved Marathi pilot."""
import csv
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build():
    with (ROOT / "reports/pilot.tsv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    result = json.loads((ROOT / "reports/claude-haiku-4-5-20251001.json").read_text(encoding="utf-8"))
    drafts = {}
    for line in result["text"].splitlines():
        if line.strip():
            identifier, sentence = line.split(" ", 1)
            if identifier in drafts:
                raise ValueError("Duplicate draft")
            drafts[identifier] = sentence
    cards = []
    for row in rows:
        identifier = row["prid"]
        if not re.fullmatch(r"\d+", identifier) or identifier not in drafts:
            raise ValueError("Missing or invalid source ID")
        text = html.escape(drafts[identifier])
        notes = html.escape(row["facts"])
        date = html.escape(row["date"])
        url = f"https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID={identifier}&reg=1&lang=9"
        cards.append(f'<article><details><summary>{text}</summary><p>तयारीतील नोंदी: {notes}</p><p>PIB मुंबई · {date} · <a href="{url}">मूळ स्रोत उघडा</a></p><p>नोंदी मूळ उतारा नाहीत. स्रोताशी पडताळणी आवश्यक आहे.</p></details></article>')
    if len(drafts) != len(rows):
        raise ValueError("Unexpected drafts")
    page = """<!doctype html><html lang="mr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>JarAI — मसुदा</title><style>
body{background:#eee6d5;color:#211b18;max-width:1100px;margin:auto;padding:1.4rem;font-family:Georgia,serif}
header{text-align:center;border-bottom:4px double #211b18}h1{font-size:4rem;margin:.4rem}
.notice{background:#f6d8a5;padding:1rem}.columns{columns:3 260px;column-gap:2rem}
article{break-inside:avoid;border-bottom:1px solid;padding:1rem 0;line-height:1.7}
summary{cursor:pointer;font-weight:bold;font-size:1.15rem}a{color:#704032}
@media(max-width:600px){h1{font-size:3rem}.columns{columns:1}}
</style><header><p>AI सहाय्यित · प्रयोग</p><h1>JarAI</h1><p>मराठी वृत्तपत्र</p></header>
<p class="notice">संपादकाची मान्यता बाकी आहे. हा प्रकाशित वृत्तपत्र नसून चाचणी मसुदा आहे. वाक्यावर क्लिक करून स्रोत पहा.</p>
<main class="columns">""" + "".join(cards) + "</main></html>"
    target = ROOT / "data/draft.html"
    target.parent.mkdir(exist_ok=True)
    target.write_text(page, encoding="utf-8")
    print(target)


if __name__ == "__main__":
    build()
