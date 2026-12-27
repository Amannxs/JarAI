"""Local editor workspace. Source text and decisions remain in ignored data/."""
import argparse
import csv
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data" / "editor.json"


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.suppressed = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.suppressed += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.suppressed:
            self.suppressed -= 1

    def handle_data(self, text):
        if not self.suppressed and text.strip():
            self.parts.append(" ".join(text.split()))


def digest(story):
    content = {k: story[k] for k in ("sentence", "passage", "source", "date")}
    return hashlib.sha256(json.dumps(content, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def ready(story):
    """Check current approval against the exact reviewed text and evidence."""
    try:
        if any(not isinstance(story[k], str) or not story[k].strip()
               for k in ("sentence", "passage", "source", "date")):
            return False
        return story.get("status") == "approved" and story.get("approved_hash") == digest(story)
    except (KeyError, TypeError):
        return False


def initialize(folder):
    with (ROOT / "reports/pilot.tsv").open(encoding="utf8") as file:
        rows = list(csv.DictReader(file, delimiter="\t"))
    result = json.loads((ROOT / "reports/claude-haiku-4-5-20251001.json").read_text(encoding="utf8"))
    drafts = dict(line.split(" ", 1) for line in result["text"].splitlines() if line.strip())
    stories = {}
    for row in rows:
        ident = row["prid"]
        path = folder / (ident + ".release")
        if not re.fullmatch(r"\d+", ident) or not path.is_file() or ident not in drafts:
            continue
        parser = TextExtractor()
        parser.feed(path.read_text(encoding="utf8"))
        # Keep all individual source text fragments for an editor to select.
        fragments = [x for x in parser.parts if len(x) >= 50 and re.search(r"[\u0900-\u097f]", x)]
        stories[ident] = {"sentence": drafts[ident], "passage": "", "fragments": fragments,
                          "source": f"https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID={ident}&reg=1&lang=9",
                          "date": row["date"], "status": "pending", "approved_hash": ""}
    STORE.parent.mkdir(exist_ok=True)
    if STORE.exists():
        raise SystemExit("Editor data already exists. Preserving it.")
    STORE.write_text(json.dumps(stories, ensure_ascii=False, indent=2), encoding="utf8")
    print(f"Prepared {len(stories)} drafts. Review each source fragment before selecting it.")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init")
    init.add_argument("folder", type=Path)
    show = sub.add_parser("show")
    show.add_argument("id")
    select = sub.add_parser("select")
    select.add_argument("id")
    select.add_argument("index", type=int, nargs="+")
    edit = sub.add_parser("edit")
    edit.add_argument("id")
    edit.add_argument("text")
    check = sub.add_parser("check")
    check.add_argument("id")
    decide = sub.add_parser("decide")
    decide.add_argument("id")
    decide.add_argument("decision", choices=["approve", "reject"])
    args = p.parse_args()
    if args.action == "init":
        initialize(args.folder)
        return
    stories = json.loads(STORE.read_text(encoding="utf8"))
    story = stories[args.id]
    if args.action == "show":
        print("Draft:", story["sentence"], "\nSource:", story["source"], "\nDate:", story["date"])
        print("Status:", story["status"])
        for i, fragment in enumerate(story["fragments"]):
            print(f"[{i}] {fragment}")
        return
    if args.action == "check":
        if ready(story):
            print("Approval matches current draft and passage. Rights and publication checks remain.")
            return
        raise SystemExit("Not ready: review and approve current draft and passage.")
    if args.action == "edit":
        if not args.text.strip():
            raise SystemExit("Draft cannot be empty.")
        story["sentence"] = args.text.strip()
        story["status"], story["approved_hash"] = "pending", ""
    elif args.action == "select":
        if any(i < 0 or i >= len(story["fragments"]) for i in args.index):
            raise SystemExit("Invalid fragment index")
        story["passage"] = "\n\n".join(story["fragments"][i] for i in dict.fromkeys(args.index))
        story["status"], story["approved_hash"] = "pending", ""
    else:
        if args.decision == "approve" and any(not isinstance(story.get(k), str) or not story[k].strip() for k in ("sentence", "passage", "source", "date")):
            raise SystemExit("Select a source passage before approval.")
        story["status"] = "approved" if args.decision == "approve" else "rejected"
        story["approved_hash"] = digest(story) if args.decision == "approve" else ""
    STORE.write_text(json.dumps(stories, ensure_ascii=False, indent=2), encoding="utf8")
    print("Saved:", story["status"], "This tool does not publish.")


if __name__ == "__main__":
    main()
