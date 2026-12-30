"""Group reviewed articles and measure their actual printed height in Chromium."""
from html import escape
from edition_plan import balanced_pages
import json
import re
from playwright.sync_api import sync_playwright

FRONT = 'Top News'
CITY = 'City & Region'
WORLD = 'Nation & World'
OPINION = 'Opinion & Explainers'
BUSINESS = 'Business & Technology'
LIFE = 'Life & Culture'
SPORT = 'Sports'


def desk(row):
    category = row['category']
    headline = row.get('editions',{}).get('en',{}).get('draft',{}).get('headline',{}).get('text','')
    if re.search(r'\b(astrology|astrological|zodiac|horoscope)\b',headline,re.I):
        return LIFE
    if re.search(r'\b(cricket|football|T20|IPL|wickets|grandmasters)\b',headline,re.I):
        return SPORT
    if category == 'Sports': return SPORT
    if category in ('Editorial','Explainer','Opinion'): return OPINION
    if category in ('Economy','Technology','Business'): return BUSINESS
    if category in ('Health','Lifestyle','Entertainment','Science'): return LIFE
    return CITY if row['region'] == 'Maharashtra' else WORLD


def sections(rows):
    groups = {name: [] for name in (FRONT,CITY,WORLD,OPINION,BUSINESS,LIFE,SPORT)}
    for i,row in enumerate(rows):
        key = desk(row)
        if key in (CITY,WORLD) and len(groups[FRONT]) < 4:
            key = FRONT
        groups[key].append(i)
    front = groups[FRONT]
    if front:
        lead = next((i for i in front if rows[i].get('image_data')),front[0])
        front.insert(0,front.pop(front.index(lead)))
    groups[WORLD].sort(key=lambda i: rows[i]['region']=='International')
    # Combine related desks for thin editions. Never synthesize an opinion column.
    if groups[BUSINESS] and groups[LIFE] and (groups[OPINION] or min(len(groups[BUSINESS]),len(groups[LIFE])) < 3):
        groups = {('Business, Tech & Life' if k==BUSINESS else k):
                  (v+groups[LIFE] if k==BUSINESS else v) for k,v in groups.items() if k!=LIFE}
    active = [(k,v) for k,v in groups.items() if v]
    if len(rows) <= 10 and len(active)>1:
        # A small bulletin shares a sheet across desks, with sports at the end.
        order = [i for _,items in active for i in items]
        photo = next((i for i in order if rows[i].get('image_data') and desk(rows[i])!=SPORT),None)
        if photo is not None:
            order.remove(photo)
            order.insert(0,photo)
        return [('Daily Briefing',order)]
    if len(rows) < 20:
        general = [i for name,items in active if name in (FRONT,CITY,WORLD) for i in items]
        features = [i for name,items in active if name not in (FRONT,CITY,WORLD) for i in items]
        if min(len(general),len(features)) < 3:
            return [('Daily Briefing',general+features)]
        return [('Top News & Regions',general),('More News',features)]
    if len(active)>1 and active[-1][0]==SPORT and len(active[-1][1])<=2:
        # A single sports brief can share the back page with features.
        name,features=active[-2]
        if name in (LIFE,'Business, Tech & Life') and len(features)>=6:
            take=5-len(active[-1][1])
            active[-1]=('Features & Sports',features[-take:]+active[-1][1])
            active[-2]=(name,features[:-take])
    if len(groups[CITY]) in (1,2) and groups[WORLD]:
        active=[(name,items) if name!=WORLD else ('Region, Nation & World',groups[CITY]+items)
                for name,items in active if name!=CITY]
    return active


STYLE = """
@page{size:350mm 550mm;margin:15mm 10mm}
*{box-sizing:border-box}
body{margin:0;color:#161b21;font:19px/1.4 Georgia,'Noto Serif Devanagari',serif}
section{width:330mm;height:518mm;display:flex;flex-direction:column;break-after:page}
section:last-child{break-after:auto}
header,footer{display:flex;align-items:center;justify-content:space-between;border-top:5px double;
 padding:9px 0;font: bold 15px Arial,sans-serif;letter-spacing:1px}
header{border-bottom:3px solid;margin-bottom:14px}
h1{font:bold 52px Georgia;margin:0;letter-spacing:-3px}
section:first-of-type h1{font-size:84px}
header b{font: bold 30px Georgia;letter-spacing:0}
span,small,a{color:#98291f}
main{flex:1;position:relative}
article{position:absolute;border-top:2px solid;padding:9px 0;overflow-wrap:anywhere}
h2{font-size:1.56em;line-height:1.18;margin:8px 0;letter-spacing:-.02em;text-wrap:balance}
.lead h2{font-size:2.15em}
p{margin:8px 0}
.copy{column-width:26em;column-gap:22px;margin:10px 0}
.copy p:first-child{margin-top:0}
.copy p:last-child{margin-bottom:0}
img{display:block;max-width:100%;width:100%;object-fit:contain;max-height:14em;margin:10px auto}
.lead img{max-height:21em}
small,a{font: bold 14px/1.4 Arial,sans-serif}
small{display:block}
a{margin-right:12px}
article>p:has(a){display:inline}
footer{font-size:13px}
sup,details{display:none}
@media screen{
 body{background:#e8e6e1}
 section{margin:20px auto;background:white;box-sizing:content-box;padding:10mm;height:auto}
 main{display:grid;grid-template-columns:repeat(6,1fr);gap:18px;align-items:start}
 article{position:static;width:auto!important;grid-column:span 3}
 .lead{grid-column:span 6}
 details{display:block;font:16px/1.5 sans-serif}
 sup{display:inline;font:12px sans-serif}
}
@media screen and (max-width:1300px){
 section{width:auto;padding:15px}main{display:block}header,footer{flex-wrap:wrap;gap:8px}
}
"""

# Try the largest readable type that fits the entire desk. At minimum size,
# keep searching for shorter articles that fit before opening another sheet.
PACK = """groups => {
 const cards = Array.from(document.querySelectorAll('article'));
 const template = document.querySelector('template');
 const pages = [];
 for (const [desk, indices] of groups) {
   let remaining = indices.slice();
   while (remaining.length) {
     const section = template.content.firstElementChild.cloneNode(true);
     document.body.append(section);
     section.querySelector('b').textContent = desk;
     const main = section.querySelector('main');
     const gap = 20, unit = (main.clientWidth + gap)/6;
     const lead = pages.length===0 || desk==='Sports';
     const layout = [];
     let minStories = remaining.length;
     const maxSize=lead ? 27 : 31;
     for (let size=maxSize;size>=18;size--) {
       main.replaceChildren();
       main.style.fontSize=size+'px';
       layout.length=0;
       for(const i of remaining){
         const a=cards[i], big=lead && i===remaining[0];
         a.classList.toggle('lead',big);
         main.append(a);
         let best=null;
         const spans=remaining.length===1 ? [6] : big ? [4,6] :
             (remaining.length<=3 ? [3,4,2,6] : [3,2,4,6]);
         for(const w of spans){
           a.style.width=(unit*w-gap)+'px';
           const h=Math.ceil(a.getBoundingClientRect().height);
           for(let x=0;x<=6-w;x++){
             let y=0;
             for(const r of layout.slice().sort((a,b)=>a.y-b.y)){
               if(x<r.x+r.w && r.x<x+w && y<r.y+r.h+gap && r.y<y+h+gap)
                 y=r.y+r.h+gap;
             }
             if(y+h>main.clientHeight-8) continue;
             const cost=y + spans.indexOf(w)*55 + x;
             if(!best || cost<best.cost) best={i,x,y,w,h,cost};
           }
         }
         if(!best){a.remove();continue}
         a.style.width=(unit*best.w-gap)+'px';
         a.style.left=(best.x*unit)+'px';
         a.style.top=best.y+'px';
         layout.push(best);
       }
       if(layout.length>=minStories) break;
       // A nearly empty continuation is avoidable when larger type can
       // redistribute a few articles across the same two sheets.
       if(size===18 && minStories===remaining.length && remaining.length>=6 &&
          remaining.length-layout.length<=2){
         minStories=Math.ceil(remaining.length*0.55);
         size=maxSize+1;
       }
     }
     if(!layout.length) throw Error('Article too tall for print');
     pages.push({desk,layout});
     remaining=remaining.filter(i=>!layout.some(r=>r.i===i));
   }
 }
 document.querySelectorAll('section').forEach((s,i)=>{
   s.querySelector('strong').textContent=(i+1)+' / '+pages.length;
   const inside = pages.map((p,j)=>[p.desk,j+1]).filter(([name,n],j)=>j && name!==pages[j-1].desk);
   if(!i && inside.length) s.querySelector('footer').textContent='INSIDE TODAY     '+inside.map(([name,n])=>name+'  '+n).join('     •     ');
 });
 if(document.querySelectorAll('article').length!==cards.length) throw Error('Story count changed');
 for(const a of document.querySelectorAll('article')){
   const box=a.getBoundingClientRect(), bounds=a.parentElement.getBoundingClientRect();
   if(box.bottom>bounds.bottom || box.right>bounds.right+1 || a.scrollWidth>a.clientWidth+1)
     throw Error('Print overflow');
 }
 return pages;
}"""


def print_edition(cards, rows, label, language, folder, groups=None):
    dates = sorted({row['date'] for row in rows if row.get('date')})
    issue = escape(' · '.join(dates)) if len(dates)==1 else 'Student edition'
    document = f"""<!doctype html><html lang="{escape(language)}"><meta charset="utf-8">
    <title>JarAI · {escape(label)}</title><style>{STYLE}</style><body>
    <template><section><header><h1>Jar<span>AI</span></h1><b></b>
    <div>{escape(label)} · {issue}</div><strong></strong></header>
    <main></main><footer>AI-assisted draft · Editorial and rights review pending · Evidence in HTML</footer>
    </section></template>{''.join(cards)}</body></html>"""
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page()
        page.emulate_media(media='print')
        page.set_content(document,wait_until='load')
        page.evaluate('document.fonts.ready')
        pages=page.evaluate(PACK,groups if groups is not None else balanced_pages(sections(rows)))
        (folder/(language+'.html')).write_text(page.content(),encoding='utf8')
        page.pdf(path=str(folder/(language+'.pdf')),print_background=True,prefer_css_page_size=True)
        browser.close()
    for sheet in pages:
        for item in sheet['layout']:
            item['story_id']=rows[item.pop('i')]['id']
    (folder/(language+'-layout.json')).write_text(json.dumps(pages,indent=2))
    return len(pages)
