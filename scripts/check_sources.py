"""Python 3.10+. Check public indexes only. No model calls or article downloads."""
import csv, html, re, sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib import request, robotparser, parse, error
from xml.etree import ElementTree as ET

IST = timezone(timedelta(hours=5, minutes=30))
sites = {
    "ABP": ("marathi.abplive.com/news/maharashtra/feed", "rights unclear"),
    "TV9": ("www.tv9marathi.com/maharashtra/feed", "restricted"),
    "Lokmat": ("www.lokmat.com/rss/maharashtra.xml", "restricted"),
    "Loksatta": ("www.loksatta.com/maharashtra/feed/", "redirect to section"),
    "PIB": ("www.pib.gov.in/RssMain.aspx?ModId=6&Lang=9&Regid=1&reg=1", "review rights"),
    "Mahasamvad": ("www.mahasamvad.in/feed/", "review rights"),
}
districts = ["Nandurbar", "Dhule", "Jalgaon", "Nashik"]
for name in districts:
    sites[name] = (name.lower()+".gov.in/notice_category/"+parse.quote("घोषणा")+"/", "permission needed")


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def get(url):
    req = request.Request(url, headers={"User-Agent": "JarAI/0.1 academic feed check"})
    with request.build_opener(NoRedirect).open(req, timeout=15) as response:
        data = response.read(4000001)
    if len(data) > 4000000:
        raise ValueError("oversize")
    return data


def live(url):
    rules = robotparser.RobotFileParser()
    body = get(parse.urljoin(url, "/robots.txt")).decode(errors="replace")
    if "<html" in body.lower():
        raise ValueError("robots unclear")
    rules.parse(body.splitlines())
    if not rules.can_fetch("JarAI", url):
        raise ValueError("robots blocked")
    return get(url)


def plain(s):
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", s)).split())


def measure(name, raw, now):
    if name in districts:
        rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", raw.decode(), re.I | re.S)
        return [sum(bool(re.search("<td", r, re.I)) for r in rows), "notice index", "", "", ""]
    if name == "Loksatta" and not raw:
        raise ValueError("empty response body")
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("unexpected markup")
    root = ET.fromstring(raw)
    if root.tag != "rss":
        raise ValueError("not RSS")
    seen, dated, recent, long, short = set(), 0, 0, 0, 0
    for item in root.findall("./channel/item"):
        link = item.findtext("link", "").strip()
        if not link or link in seen or not re.search("[ऀ-ॿ]", item.findtext("title", "")):
            continue
        seen.add(link)
        words = max(len(plain(item.findtext(field, "")).split())
                    for field in ("description", "{*}encoded"))
        long += words >= 120
        short += 0 < words < 120
        try:
            date = parsedate_to_datetime(item.findtext("pubDate", "").strip())
            if date.tzinfo is None:
                date = date.replace(tzinfo=IST)
            dated += 1
            recent += now - timedelta(days=1) < date <= now
        except (ValueError, TypeError, OverflowError):
            pass
    return [len(seen), "RSS", long, short, recent if dated == len(seen) and dated else ""]


def main():
    # Optional arguments replay previously obtained local samples for the same time window.
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    now = datetime.fromisoformat(sys.argv[2]) if folder else datetime.now(IST)
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["as_of", "source", "rights_or_issue", "items", "format", "long", "short", "last_24h_visible", "url"])
    for name, (path, rights) in sites.items():
        url = "https://" + path
        try:
            if not folder and name in ("TV9", "Lokmat", "Loksatta"):
                raise ValueError("held by terms")
            raw = (folder / (name+".sample")).read_bytes() if folder else live(url)
            values = measure(name, raw, now)
        except error.HTTPError as exc:
            values = ["", f"HTTP {exc.code}", "", "", ""]
        except (OSError, ET.ParseError, ValueError) as exc:
            values = ["", str(exc)[:65], "", "", ""]
        out.writerow([now.isoformat(), name, rights, *values, url])


if __name__ == "__main__":
    main()
