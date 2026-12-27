"""Run once with --spend. Each model gets one batch of ten fact notes."""
import json, os, sys, time, urllib.request, urllib.error
from pathlib import Path
from check_anthropic import NoRedirect

root = Path(__file__).resolve().parents[1] / "reports"
rates = {"claude-haiku-4-5-20251001": (1, 5), "claude-sonnet-4-6": (3, 15)}
prompt = """For each TSV row write one short natural Marathi newspaper sentence.
Use only facts in that row. Preserve numbers, uncertainty, attribution and names.
Date is the PIB release date, not necessarily event date. Do not name children.
No commentary or markdown. Output one line per row: PRID then a space then sentence.
""" + (root / "pilot.tsv").read_text(encoding="utf8")
if sys.argv[1:] != ["--spend"] or len(prompt.encode()) > 6000:
    sys.exit("Requires --spend and a prompt under 6000 bytes.")
for model, (inp, out) in rates.items():
    target = root / (model + ".json")
    if target.exists():
        continue
    data = dict(model=model, max_tokens=1800, temperature=0,
                messages=[dict(role="user", content=prompt)])
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", json.dumps(data).encode(),
        {"Content-Type":"application/json","anthropic-version":"2023-06-01",
         "x-api-key":os.environ["ANTHROPIC_API_KEY"]})
    start = time.monotonic()
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=90) as reply:
            result = json.load(reply)
    except urllib.error.HTTPError as exc:
        sys.exit(f"HTTP {exc.code}, check account and credit balance before retry.")
    usage = result["usage"]
    a, b = usage["input_tokens"], usage["output_tokens"]
    report = dict(model=result["model"], seconds=round(time.monotonic()-start,2),
        input_tokens=a, output_tokens=b, estimated_usd=(inp*a+out*b)/1e6,
        stop=result["stop_reason"], text=result["content"][0]["text"])
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print(model, a, b, report["estimated_usd"])
