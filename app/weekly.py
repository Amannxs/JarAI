"""Print the editorial selection for the 27 December Marathi weekly."""
import base64
import csv
import json
from html import escape
from pathlib import Path

import fitz
from playwright.sync_api import sync_playwright
from weekly_collect import OUT

APP = Path(__file__).parent
DATA = OUT.parent
PLAN = []
for line in (APP/'issue_20261227.txt').read_text().splitlines():
    section, ids = line.split('|')
    PLAN.append((section, list(map(int,ids.split()))))

# Copy desk corrections keyed by release ID, independent of API ordering.
HEADS = {
    226371:'१७४ प्रवाशांचे प्राण वाचवणाऱ्या कॅप्टन मच्छार यांचा सत्कार',
    226224:'विमानतळांची कामे वेगाने पूर्ण करा',
    226182:'मुंबईहून आंतरराष्ट्रीय उड्डाणे वाढवण्याची एअर इंडियाची योजना',
    226148:'नागपूरच्या शासकीय रुग्णालयात हृदय प्रत्यारोपण यशस्वी',
    226076:'नागपुरात म्हाडाच्या प्रशासकीय इमारतीचे भूमिपूजन',
    226035:'अकरावी प्रवेशाची अंतिम फेरी ३० डिसेंबरपर्यंत',
    226312:'शिक्षणातून समतेचा मार्ग दाखवणारे डॉ. देशमुख',
    226017:'तिलारी राखीव क्षेत्राला वाजपेयींचे नाव',
    226085:'अमृत दुर्गोत्सवाचा नवा विश्वविक्रम',
    226402:'आटपाडीसाठी टेंभूची कामे तातडीने पूर्ण करा',
    226344:'महाराष्ट्रातील तिघांना राष्ट्रीय बाल पुरस्कार',
    226330:'मुख्यमंत्र्यांचे नंदुरबारमध्ये आगमन',
    226394:'दुग्ध व कृषी प्रदर्शनातून नवे तंत्र शिका',
    226263:'वस्त्रोद्योग धोरणाला २०३० पर्यंत मुदतवाढ',
}
CAPTIONS = [
    ('नवी दिल्ली','महाराष्ट्र सदनात माजी केंद्रीय कृषिमंत्री डॉ. पंजाबराव देशमुख यांच्या जयंतीनिमित्त त्यांच्या प्रतिमेला पुष्पहार अर्पण करण्यात आला.'),
    ('मंत्रालय','मुंबईत डॉ. देशमुख यांना अभिवादन करण्यासाठी सहायक कक्ष अधिकारी अमोल चव्हाण यांच्यासह मंत्रालयातील अधिकारी व कर्मचारी उपस्थित होते.'),
    ('लोकभवन','राज्यपाल जिष्णु देव वर्मा यांनी डॉ. देशमुख यांच्या प्रतिमेला पुष्पांजली वाहिली. लोकभवनातील अधिकारी आणि कर्मचारी उपस्थित होते.'),
    ('महाराष्ट्र सदन','वीर बाल दिनानिमित्त नवी दिल्लीत गुरु गोबिंदसिंग यांचे सुपुत्र बाबा जोरावरसिंग आणि बाबा फतेहसिंग यांच्या बलिदानाचे स्मरण करण्यात आले.'),
    ('मंत्रालय','कौशल्य विकासमंत्री मंगलप्रभात लोढा यांनी मुंबईतील मंत्रालयात दोन्ही साहिबजाद्यांच्या प्रतिमेला पुष्पहार अर्पण केला.'),
    ('लोकभवन','राज्यपाल जिष्णु देव वर्मा यांनी महाराष्ट्र लोकभवनात साहिबजाद्यांना आदरांजली वाहिली. राज्यपालांचे सहसचिव एस. रामामूर्ती उपस्थित होते.'),
    ('वर्षा निवासस्थान','माजी पंतप्रधान अटलबिहारी वाजपेयी यांच्या जयंतीनिमित्त मुख्यमंत्री देवेंद्र फडणवीस यांनी मुंबईत त्यांच्या प्रतिमेला पुष्पांजली अर्पण केली.'),
    ('मंत्रालय','मुंबई उपनगरचे सहपालकमंत्री मंगलप्रभात लोढा यांनी मंत्रालयात वाजपेयी यांच्या प्रतिमेला पुष्पांजली वाहून अभिवादन केले.'),
    ('लोकभवन','मुंबईतील लोकभवनात राज्यपाल जिष्णु देव वर्मा यांनी वाजपेयी यांच्या प्रतिमेला पुष्पांजली अर्पण केली. राज्यपालांचे सहसचिव एस. रामामूर्तीही उपस्थित होते.'),
]
GROUPS = ['डॉ. पंजाबराव देशमुख जयंती','वीर बाल दिन','अटलबिहारी वाजपेयी जयंती']
NUM = str.maketrans('0123456789','०१२३४५६७८९')


def article(row, span, lead, caption=None):
    key = row['id']
    if caption:
        head, body = caption
        paras = [body]
    else:
        draft = json.loads((OUT/f'{key}.json').read_text())
        head = HEADS.get(key,draft['headline'])
        paras = [p.replace('दिसंबर २२२ रोजी','२२ डिसेंबर रोजी').replace('नागपूरात','नागपुरात')
                 .replace('सुधारणेचे माध्यमातून','सुधारणेच्या माध्यमातून') for p in draft['paragraphs']]
        if key == 226371:
            paras[1] = ('महासंवादच्या वृत्तानुसार, सप्टेंबर २०२६ मध्ये दुबईहून तेल अवीवला जाणाऱ्या विमानात '
                        'संकट निर्माण झाले होते. कॅप्टन मच्छार यांनी प्रसंगावधान राखून विमानातील १७४ प्रवाशांचे '
                        'प्राण वाचवले. या घटनेविषयी मुख्यमंत्र्यांनी त्यांच्याशी चर्चा केली.')
    picture = ''
    if row['photo']:
        b64 = base64.b64encode((OUT/f'{key}.jpg').read_bytes()).decode()
        picture = f'<img src="data:image/jpeg;base64,{b64}" alt="{escape(head)}">'
    text = ''.join('<p>'+escape(p)+'</p>' for p in paras)
    day = row['date'][-2:].translate(NUM)
    size = 2.0 if lead else (1.52 if span>2 else 1.36)
    cols = 2 if span>=4 and not caption else 1
    return f"""<article style="grid-column:span {span};--ratio:{size}">
    <div class="story"><a href="{escape(row['url'])}">{day} डिसेंबर · महासंवाद ↗</a>
    <h2>{escape(head)}</h2>{picture}<div class="copy" style="column-count:{cols}">{text}</div></div></article>"""


def build(rows):
    pages = []
    index = []
    for number,(section,ids) in enumerate(PLAN,1):
        gallery = number == len(PLAN)
        bands = [(3,2,3)]*3 if gallery else [(5,3),(3,3,2),(4,4)]
        content = ''
        i = 0
        for k,band in enumerate(bands):
            content += '<section>'
            if gallery:
                content += f'<h3>{GROUPS[k]}</h3>'
            content += '<div class="row">'
            for span in band:
                r = rows[ids[i]]
                index.append([number,section,r['id'],r['date'],r['url'],r['photo']])
                content += article(r,span,i==0 and not gallery,CAPTIONS[i] if gallery else None)
                i += 1
            content += '</div></section>'
        page = f'{number:02}'.translate(NUM)
        pages.append(f"""<main class="{'gallery' if gallery else ''}">
        <header><strong>Jar<b>AI</b></strong><h1>{section}</h1><aside>साप्ताहिक विशेषांक<br>२० – २७ डिसेंबर २०२६</aside><em>{page}</em></header>
        <div class="news">{content}</div>
        <footer><span>वृत्त व छायाचित्रे · महासंवाद, महाराष्ट्र शासन</span><span>शैक्षणिक नमुना · AI संपादन · तथ्य व पुनर्वापर परवानगी तपासणी बाकी</span></footer></main>""")
    assert len(index)==len(rows)==len(set(x[2] for x in index))
    with (DATA/'weekly-sources.csv').open('w',encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['page','section','id','date','source','image'])
        writer.writerows(index)
    style = (APP/'weekly.css').read_text()
    script = (APP/'weekly.js').read_text()
    return f'<!doctype html><html lang="mr"><meta charset="utf-8"><title>JarAI | साप्ताहिक</title><style>{style}</style>{"".join(pages)}<script>{script}</script></html>'


if __name__ == '__main__':
    rows = {r['id']:r for r in json.loads((OUT/'sources.json').read_text())}
    source = DATA/'JarAI-weekly.html'
    source.write_text(build(rows))
    pdf = DATA/'JarAI-weekly.pdf'
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        page = browser.new_page()
        page.emulate_media(media='print')
        page.set_content(source.read_text())
        page.evaluate('document.fonts.ready')
        print(page.evaluate('fitEdition()'))
        page.pdf(path=str(pdf),print_background=True,prefer_css_page_size=True)
        browser.close()
    with fitz.open(pdf) as doc:
        assert len(doc)==len(PLAN)
        for p,(_,ids) in zip(doc,PLAN):
            links = {l.get('uri') for l in p.get_links()}
            assert all(rows[i]['url'] in links for i in ids)
            assert len(p.get_images())==sum(bool(rows[i]['photo']) for i in ids)
            assert abs(p.rect.width-350*72/25.4)<1 and abs(p.rect.height-550*72/25.4)<1

    # Keep the earlier PIB sample distinct from the new collection.
    old = DATA/'broadsheet.html'
    if old.exists():
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
            page = browser.new_page()
            page.set_content(old.read_text().replace('अप्रकाशित नमुना · पान १','राष्ट्रीय पुरवणी · पान १५'))
            supplement = page.pdf(print_background=True,prefer_css_page_size=True)
            browser.close()
        with fitz.open(pdf) as doc, fitz.open(stream=supplement,filetype='pdf') as extra:
            assert len(extra)==1 and len(extra[0].get_links())==14
            doc.insert_pdf(extra)
            doc.set_toc([[1,title,i] for i,(title,_) in enumerate(PLAN,1)]+[[1,'राष्ट्रीय पुरवणी',15]])
            doc.save(DATA/'JarAI-special.pdf',garbage=3,deflate=True)
        with fitz.open(DATA/'JarAI-special.pdf') as doc:
            assert len(doc)==15
            print(len({l['uri'] for p in doc for l in p.get_links()}),sum(len(p.get_images()) for p in doc))
