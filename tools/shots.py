"""Builds the site with a stub Arabic file, serves it locally and takes Playwright screenshots of every page.

    .venv/bin/pip install -r tools/requirements.txt
    .venv/bin/python tools/shots.py --out <folder for the PNGs>

Desktop (1440 wide) and phone (390 wide), light and dark, full page; the Arabic stub (an empty ar.json, so every text
falls back to English) checks the right-to-left layout. Without Playwright's browser (`.venv/bin/playwright install
chromium`), pass any Chromium with --chromium. Each page is also checked for horizontal overflow and for
requests that fail or leave the local server.
"""

import argparse
import functools
import http.server
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
VIEWPORTS = {"desktop": {"width": 1440, "height": 900}, "phone": {"width": 390, "height": 844}}
PAGES = [("landing", ""), ("support", "support/"), ("privacy", "privacy/")]


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # the default 5 resets some of the browser's parallel connections


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--chromium", help="a Chromium executable, when Playwright's own build is not installed")
    ap.add_argument("--config", type=Path, default=REPO / "site" / "config.json", help="e.g. a copy with the switches on")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    tmp = Path(tempfile.mkdtemp(prefix="fh-site-shots-"))
    l10n = tmp / "l10n"
    l10n.mkdir()
    shutil.copy(REPO / "site" / "l10n" / "en.json", l10n)
    (l10n / "ar.json").write_text('{"langName": "Arabic (stub)"}\n')
    site = tmp / "site"
    subprocess.run([sys.executable, str(REPO / "site" / "build.py"), "--out", str(site), "--l10n", str(l10n),
                    "--config", str(a.config)],
                   check=True)

    server = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    problems = []

    runs = [(page, path, vp, scheme, "en") for page, path in PAGES for vp in VIEWPORTS for scheme in ("light", "dark")]
    runs += [("landing", "ar/", vp, "light", "ar") for vp in VIEWPORTS]
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=a.chromium)
        for page_name, path, vp, scheme, lang in runs:
            ctx = browser.new_context(viewport=VIEWPORTS[vp], color_scheme=scheme, device_scale_factor=1)
            page = ctx.new_page()
            failed = []
            page.on("requestfailed", lambda r: failed.append(f"{r.url} ({r.failure})"))
            page.on("request", lambda r: None if r.url.startswith(base) else failed.append("outside: " + r.url))
            page.goto(base + path, wait_until="networkidle")
            page.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager')")
            page.wait_for_load_state("networkidle")
            overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            if overflow > 0:
                problems.append(f"{lang} {page_name} {vp} {scheme}: {overflow}px horizontal overflow")
            if failed:
                problems.append(f"{lang} {page_name} {vp} {scheme}: requests failed: {failed}")
            name = f"{lang}-{page_name}-{vp}-{scheme}.png"
            page.screenshot(path=str(a.out / name), full_page=True)
            print(f"shot {name}")
            ctx.close()
        browser.close()
    server.shutdown()
    shutil.rmtree(tmp)
    for x in problems:
        print("PROBLEM", x)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
