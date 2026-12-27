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
    ("2355507", "नवी दिल्ली", "राष्ट्रपतींच्या हस्ते बाल पुरस्कारांचे वितरण",
     "विज्ञान भवनात राष्ट्रपती द्रौपदी मुर्मू यांच्या हस्ते प्रधानमंत्री राष्ट्रीय बाल पुरस्कारांचे वितरण झाले."),
    ("2355629", "देश", "‘मन की बात’मध्ये वर्षाचा आढावा",
     "‘मन की बात’च्या १४१ व्या भागात नरेंद्र मोदी यांनी वर्षभरातील घटनांवर चर्चा केली."),
    ("2355365", "मध्य प्रदेश", "नीमचमध्ये लचित बोरफुकन यांच्या पुतळ्याचे अनावरण",
     "अहोम सेनापती लचित बोरफुकन यांच्या पुतळ्याचे अनावरण अमित शाह यांनी केले."),
]


def build():
    with (ROOT / "reports/pilot.tsv").open(encoding="utf8") as stream:
        rows = {row["prid"]: row for row in csv.DictReader(stream, delimiter="\t")}
    panels = []

    def link(text, pid, notes, original=False):
        if not notes or not all(n.strip() for n in notes):
            raise ValueError("Missing evidence")
        key = f"note-{len(panels)}"
        url = f"https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID={pid}&amp;reg=1&amp;lang=9"
        content = ''.join(f'<p>{escape(n)}</p>' for n in notes)
        label = "मूळ प्रसिद्धिपत्रकातील उतारे" if original else "मसुद्यासाठी वापरलेल्या नोंदी"
        panels.append(f'<section id="{key}" popover><button popovertarget="{key}" popovertargetaction="hide" aria-label="बंद करा">×</button>'
                      f'<b>{label}</b>{content}'
                      f'<a href="{url}" target="_blank" rel="noopener">PIB मुंबई · {escape(rows[pid]["date"])} ↗</a>'
                      '<small>संपादकीय पडताळणी बाकी आहे.</small></section>')
        return f'<span class="claim" role="button" tabindex="0" data-note="{key}" aria-controls="{key}">{escape(text)}</span>'

    result = json.loads((DATA / "passage.json").read_text(encoding="utf8"))
    notes = result["notes"]
    # Checked against the local Nagpur release. Fail if the extraction order changes.
    fragments = json.loads((DATA / "editor.json").read_text(encoding="utf8"))["2355467"]["fragments"]
    anchors = {1: "नागपूरमध्ये", 2: "100 पेक्षा जास्त", 5: "धोक्यांचे विश्लेषण", 6: "दुसऱ्या दिवशी"}
    for index, phrase in anchors.items():
        if phrase not in fragments[index]:
            raise ValueError("Recheck PIB passage mapping")
    mapping = {1: 1, 2: 1, 3: 2, 4: 2, 5: 5, 6: 6}

    def lead(text, ids):
        if any(type(i) is not int or not 1 <= i <= len(notes) for i in ids):
            raise ValueError("Unknown note ID")
        indexes = dict.fromkeys(mapping[i] for i in ids)
        return link(text, "2355467", [fragments[i] for i in indexes], original=True)

    title = lead("नागपुरात औद्योगिक सुरक्षेचे धडे", [1])
    deck = lead("अपघात प्रतिबंधावर भर", [5]) + "  •  " + lead("दुसऱ्या दिवशी एनडीआरएफचे प्रात्यक्षिक", [6])
    intro = lead("नागपूरमध्ये विविध उद्योगांतील १०० हून अधिक सुरक्षा अधिकाऱ्यांनी औद्योगिक सुरक्षेचे दोन दिवसांचे प्रशिक्षण पूर्ण केले.", [1, 3])
    organizer = lead("रसायने आणि पेट्रोकेमिकल्स विभाग व चंद्रपूरच्या सीआयपीईटीने हा कार्यक्रम आयोजित केला.", [2])
    body = [lead(item["text"], item["evidence"]) for item in result["draft"]["sentences"]
            if item["evidence"] not in ([2], [3])]
    purpose = body.pop(0)
    body.insert(1, lead("तज्ज्ञांनी औद्योगिक जोखीम ओळखण्याच्या आणि तिचे मूल्यांकन करण्याच्या पद्धती समजावून सांगितल्या.", [5]))
    body.append(lead("या सरावातून अधिकाऱ्यांना आपत्कालीन परिस्थितीत प्रतिसाद कसा द्यावा आणि त्यासाठी कोणती तयारी करावी याची माहिती मिळाली.", [6]))
    paragraphs = ''.join('<p>' + ' '.join(body[i:i+2]) + '</p>' for i in range(0, len(body), 2))
    all_stories = json.loads((DATA / "editor.json").read_text(encoding="utf8"))
    # Source excerpts were manually checked against each saved PIB release.
    refs = {
        "2355355": ([5], "पेन्शनधारक"),
        "2355549": ([1, 4], "शैक्षणिक"),
        "2355571": ([1], "राणासन"),
        "2355507": ([1], "विज्ञान भवन"),
        "2355629": ([0, 1], "मन की बात"),
        "2355365": ([3], "नीमच"),
    }
    briefs = []
    for pid, section, headline, text in BRIEFS:
        indexes, anchor = refs[pid]
        fragments = all_stories[pid]["fragments"]
        evidence = [fragments[i] for i in indexes]
        if not any(anchor in fragment for fragment in evidence):
            raise ValueError(f"Recheck source mapping for {pid}")
        image_path = DATA / f"{pid}.jpg"
        photo = ""
        if pid in ("2355355", "2355549") and image_path.exists():
            encoded = base64.b64encode(image_path.read_bytes()).decode()
            photo = f'<figure><img src="data:image/jpeg;base64,{encoded}" alt="PIB कडील संबंधित चित्र"><figcaption>स्रोत · PIB मुंबई · पुनर्वापर तपासणे बाकी</figcaption></figure>'

        copy = ' '.join(link(s.rstrip(".") + ".", pid, evidence, original=True) for s in text.replace("डॉ. ", "डॉ. ").split(". ") if s)
        briefs.append(f'<article><b>{section}</b><h3>{link(headline,pid,evidence,original=True)}</h3>{photo}<p>{copy}</p></article>')
    image = base64.b64encode((DATA / "pib-preview.jpg").read_bytes()).decode()
    return Template((APP / "front.html").read_text(encoding="utf8")).substitute(
        intro=intro, organizer=organizer, purpose=purpose, title=title, deck=deck, image=image, body=paragraphs, side=''.join(briefs[:3]),
        bottom=''.join(briefs[3:]), panels=''.join(panels))


if __name__ == "__main__":
    (DATA / "passage-preview.html").write_text(build(), encoding="utf8")
