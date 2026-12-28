"""Read-only smoke checks for the local Compose stack. No account or paid calls."""
import json
import subprocess
from urllib.error import HTTPError
from urllib.request import urlopen


def check_stack():
    base = "http://127.0.0.1:8780"
    with urlopen(base + "/healthz", timeout=10) as response:
        if json.load(response).get("status") != "ok":
            raise RuntimeError("API health check failed")
    with urlopen(base + "/api/v1/admin", timeout=10) as response:
        if b"/admin-assets/assets/" not in response.read():
            raise RuntimeError("React dashboard bundle missing")
    try:
        with urlopen(base + "/api/v1/editions", timeout=10):
            raise RuntimeError("Private reader accessible without login")
    except HTTPError as exc:
        if exc.code != 401:
            raise
    check = """
import faiss, onnxruntime, fitz
from playwright.sync_api import sync_playwright
from pathlib import Path
import os
if not os.access(Path('data'),os.W_OK):
    raise RuntimeError('Worker volume is read-only')
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    page = browser.new_page()
    page.set_content('<p>JarAI · समाचार · बातम्या</p>')
    with fitz.open(stream=page.pdf(), filetype='pdf') as doc:
        if len(doc) != 1 or 'JarAI' not in doc[0].get_text():
            raise RuntimeError('Print engine failed')
    browser.close()
"""
    subprocess.run(["docker", "compose", "exec", "-T", "worker", "python", "-c", check], check=True)
    print("API, dashboard, private access, worker storage, RAG imports and PDF rendering passed.")


if __name__ == "__main__":
    check_stack()
