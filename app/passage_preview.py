"""Build the offline front page for the December Marathi pilot."""
import base64
import csv
import json
from html import escape
from pathlib import Path
from string import Template

APP = Path(__file__).resolve().parent
ROOT = APP.parent
DATA = ROOT / "data"
# Editorial selections for this sample issue, keyed by PIB release.
BRIEFS = [
    ("2355355", "निवृत्तिवेतन", "पेन्शन सेवांसाठी एकच पोर्टल",
     "डॉ. जितेंद्र सिंह यांनी ‘एक पेन्शनधारक, एक पोर्टल’ या उपक्रमाची घोषणा केली. रेल्वे आणि संरक्षण विभागासह केंद्राच्या विविध विभागांच्या पेन्शन सेवा एकत्र आणण्याची योजना आहे."),
    ("2355549", "शिक्षण", "उच्च शिक्षणासाठी सवलतीच्या दरात कर्ज",
     "एनएसएफडीसीच्या योजनेत अनुसूचित जातीच्या पात्र विद्यार्थ्यांना सवलतीच्या दरात कर्ज मिळते. भारतात किंवा परदेशात तांत्रिक आणि व्यावसायिक शिक्षणासाठी ही सुविधा आहे."),
    ("2355571", "गुजरात", "राणासनमध्ये गॅस जोडणीचे उद्घाटन",
     "गांधीनगरमधील राणासन गावात पाइपद्वारे नैसर्गिक वायू पुरवठ्यासाठी दिलेल्या जोडणीचे उद्घाटन अमित शाह यांनी केले."),
    ("2355629", "देश", "‘मन की बात’मध्ये वर्षाचा आढावा",
     "‘मन की बात’च्या १४१ व्या भागात नरेंद्र मोदी यांनी वर्षभरातील घटनांवर चर्चा केली."),
    ("2355365", "मध्य प्रदेश", "नीमचमध्ये लचित बोरफुकन यांच्या पुतळ्याचे अनावरण",
     "अहोम सेनापती लचित बोरफुकन यांच्या पुतळ्याचे अनावरण अमित शाह यांनी केले."),
]


def build():
    with (ROOT / "reports/pilot.tsv").open(encoding="utf8") as stream:
        rows = {row["prid"]: row for row in csv.DictReader(stream, delimiter="\t")}
    panels = []

    def link(text, pid, notes):
        if not notes or not all(n.strip() for n in notes):
            raise ValueError("Missing evidence")
        key = f"note-{len(panels)}"
        url = f"https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID={pid}&amp;reg=1&amp;lang=9"
        content = ''.join(f'<p>{escape(n)}</p>' for n in notes)
        panels.append(f'<section id="{key}" popover><button popovertarget="{key}" popovertargetaction="hide" aria-label="बंद करा">×</button>'
                      f'<b>मसुद्यासाठी वापरलेल्या नोंदी</b>{content}'
                      f'<a href="{url}" target="_blank" rel="noopener">PIB मुंबई · {escape(rows[pid]["date"])} ↗</a>'
                      '<small>या नोंदींची मूळ प्रसिद्धिपत्रकाशी पडताळणी बाकी आहे.</small></section>')
        return f'<span class="claim" role="button" tabindex="0" data-note="{key}" aria-controls="{key}">{escape(text)}</span>'

    result = json.loads((DATA / "passage.json").read_text(encoding="utf8"))
    notes = result["notes"]

    def lead(text, ids):
        if any(type(i) is not int or not 1 <= i <= len(notes) for i in ids):
            raise ValueError("Unknown note ID")
        return link(text, "2355467", [notes[i-1] for i in ids])

    title = lead("नागपुरात औद्योगिक सुरक्षेचे धडे", [1])
    deck = lead("दोन दिवसांचे प्रशिक्षण", [1]) + ' · ' + lead("१०० हून अधिक सुरक्षा अधिकाऱ्यांचा सहभाग", [3])
    body = [lead("नागपूरमध्ये विविध उद्योगांतील १०० हून अधिक सुरक्षा अधिकाऱ्यांनी औद्योगिक सुरक्षेचे दोन दिवसांचे प्रशिक्षण पूर्ण केले.", [1, 3])]
    for item in result["draft"]["sentences"]:
        if item["evidence"] != [3]:  # Attendance is already in the lead.
            body.append(lead(item["text"], item["evidence"]))
    paragraphs = ''.join('<p>' + ' '.join(body[i:i+2]) + '</p>' for i in range(0, len(body), 2))
    briefs = []
    for pid, section, headline, text in BRIEFS:
        evidence = [rows[pid]["facts"]]
        copy = ' '.join(link(s.rstrip(".") + ".", pid, evidence) for s in text.replace("डॉ. ", "डॉ. ").split(". ") if s)
        briefs.append(f'<article><b>{section}</b><h3>{link(headline,pid,evidence)}</h3><p>{copy}</p></article>')
    image = base64.b64encode((DATA / "pib-preview.jpg").read_bytes()).decode()
    return Template((APP / "front.html").read_text(encoding="utf8")).substitute(
        title=title, deck=deck, image=image, body=paragraphs, side=''.join(briefs[:3]),
        bottom=''.join(briefs[3:]), panels=''.join(panels))


if __name__ == "__main__":
    (DATA / "passage-preview.html").write_text(build(), encoding="utf8")
