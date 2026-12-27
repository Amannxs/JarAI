"""Cache one batch of recent Maharashtra government releases and inline photos."""
import concurrent.futures
import html
import json
import re
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from PIL import Image, ImageOps

OUT = Path(__file__).resolve().parents[1] / 'data/week'
HOST = 'https://www.mahasamvad.in'


def clean(s):
    return ' '.join(html.unescape(re.sub('<[^>]+>', '', s)).split())


def collect(post):
    body = post['content']['rendered']
    paragraphs = [clean(s) for s in re.findall(r'<p\b[^>]*>(.*?)</p>', body, re.S)]
    if not any(paragraphs):
        paragraphs = [clean(body.replace('</div>', ' '))]
    photo = ''
    for src in re.findall(r'<img\b[^>]*?\ssrc="([^"]+)"', body)[:2]:
        u = urlsplit(src)
        if u.hostname not in ('mahasamvad.in','www.mahasamvad.in') or not u.path.startswith('/wp-content/uploads/'):
            continue
        url = 'https://' + u.hostname + quote(u.path,safe='/%')
        try:
            path = OUT / f"{post['id']}.jpg"
            with urlopen(Request(url,headers={'User-Agent':'JarAI student edition/1.0'}),timeout=15) as response:
                img = ImageOps.exif_transpose(Image.open(BytesIO(response.read(12000000))))
            if min(img.size)<200:
                continue
            img.thumbnail((1150,900))
            img.convert('RGB').save(path,quality=86)
            photo = url
            break
        except (OSError,ValueError):
            continue
    return dict(id=post['id'],date=post['date'][:10],url=post['link'],title=clean(post['title']['rendered']),
                photo=photo,body='\n'.join(p for p in paragraphs if len(p)>25))


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    path = OUT / 'posts.json'
    if not path.exists():
        path.write_bytes(urlopen(HOST+'/wp-json/wp/v2/posts?per_page=100',timeout=40).read())
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        rows = list(pool.map(collect,json.loads(path.read_bytes())))
    (OUT/'sources.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    print(len(rows),sum(bool(r['photo']) for r in rows))
