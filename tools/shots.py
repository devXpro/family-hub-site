"""Builds the site, serves it locally, takes Playwright screenshots of every page and checks each one's layout.

    .venv/bin/pip install -r tools/requirements.txt
    .venv/bin/python tools/shots.py --out <folder for the PNGs>
    .venv/bin/python tools/shots.py --out <folder> --langs en,ar --widths 1440,390 --schemes dark   # a part of it
    .venv/bin/python tools/shots.py --out <folder> --no-shots                                       # checks only

Every language's landing and support pages, the privacy policy and the 404 page (English, the 404 at a missing
path, as GitHub Pages serves it), at 1440, 1024, 768, 390 and 360 px wide, light and dark, full page. Without
Playwright's browser (`.venv/bin/playwright install chromium`), pass any Chromium with --chromium; --browser webkit
renders as Safari does (`.venv/bin/python -m playwright install webkit`).

Each page fails the run when:
- it scrolls sideways;
- the header does not fit on one line: the brand, a section link, GitHub or the language button wraps, or the
  section links take more than one row or more than their room;
- a text sticks out of its box (buttons, pills, nodes, cards, FAQ questions, menu entries, labels);
- a button, the App Store link or the language button leaves a single word alone on its last line (two characters
  or fewer in Chinese);
- a request fails or leaves the local server.
Headings and FAQ questions with a single word alone on their last line are listed as notes. Everything is written
to <out>/checks.txt as well.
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
sys.path.insert(0, str(REPO / "site"))
from build import LANGS  # noqa: E402  (the languages and their order)
HEIGHTS = {1440: 900, 1024: 768, 768: 1024, 390: 844, 360: 780}  # a desktop, a small laptop, a tablet, two phones

CHECKS = r"""() => {
  const out = {overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
               header: [], spill: [], lone: [], notes: []};
  const name = el => {
    let s = el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + [...el.classList].map(c => '.' + c).join('');
    const sec = el.closest('section, header, footer');
    return sec && sec !== el ? `${sec.id || sec.className.split(' ')[0] || sec.tagName.toLowerCase()} ${s}` : s;
  };
  const shown = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const tiny = el => { const r = el.getBoundingClientRect(); return r.width <= 1 || r.height <= 1; };  // visually hidden
  const hidden = el => tiny(el) || el.closest('.sr, .skip, [popover]:not(:popover-open), details:not([open]) > :not(summary)');
  const HAN = /[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]/;
  const TOKEN = /[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff][\u3000-\u303f\uff00-\uffef]*|[^\s\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]+/g;
  // The lines of an element's text, each with its words (a Chinese character counts as a word)
  const lines = el => {
    const words = [];
    const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (tw.nextNode()) {
      const t = tw.currentNode;
      if (hidden(t.parentElement)) continue;
      for (const m of t.textContent.matchAll(TOKEN)) {
        const rg = document.createRange();
        rg.setStart(t, m.index);
        rg.setEnd(t, m.index + m[0].length);
        const rs = [...rg.getClientRects()].filter(r => r.width > 0);
        if (rs.length) words.push({w: m[0], top: rs[0].top, h: rs[0].height, l: rs[0].left, r: rs[rs.length - 1].right});
      }
    }
    const ls = [];
    for (const w of words) {
      const last = ls[ls.length - 1];
      if (last && Math.abs(w.top - last.top) < w.h * 0.5) {
        last.words.push(w.w);
        last.l = Math.min(last.l, w.l);
        last.r = Math.max(last.r, w.r);
      } else ls.push({top: w.top, words: [w.w], l: w.l, r: w.r});
    }
    return ls;
  };
  // The word alone on an element's last line, if any; short: only when that line is under half the widest one
  const lone = (el, short) => {
    const ls = lines(el);
    if (ls.length < 2) return '';
    const last = ls[ls.length - 1];
    const han = HAN.test(el.textContent);
    const alone = han ? last.words.join('').replace(/[\s\u3000-\u303f\uff00-\uffef]/g, '').length <= 2
                      : last.words.length === 1;
    const widest = Math.max(...ls.map(x => x.r - x.l));
    return alone && (!short || last.r - last.l < widest / 2) ? last.words.join('') : '';
  };

  // The header on one line
  for (const el of document.querySelectorAll('.top .brand, .top .sections a, .top .gh, .top .langs-btn')) {
    if (shown(el) && lines(el).length > 1) out.header.push(`${name(el)} "${el.textContent.trim()}" wraps`);
  }
  const nav = document.querySelector('.top .sections');
  if (nav && shown(nav)) {
    const rows = new Set([...nav.querySelectorAll('li')].map(li => Math.round(li.getBoundingClientRect().top)));
    if (rows.size > 1) out.header.push(`the section links take ${rows.size} rows`);
    const ul = nav.querySelector('ul');
    if (ul.scrollWidth > nav.clientWidth + 1) out.header.push(`the section links need ${ul.scrollWidth - nav.clientWidth}px more`);
  }
  const bar = document.querySelector('.top .bar');
  if (bar && bar.scrollWidth > bar.clientWidth + 1) out.header.push(`the header is ${bar.scrollWidth - bar.clientWidth}px too wide`);

  // Text that sticks out of its box
  const BOX = '.btn, .store-link, .pill, .soon-pill, .points li, .node, .hub, .card, .faq summary, .nf li, .langs-menu a, ' +
              '.top .sections a, .top .gh, .top .langs-btn, .top .brand, .link-label, .col-title, .steps li, .foot nav a, ' +
              '.app-line, .lead, .sub, h1, h2, h3';
  const seen = new Set();
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (tw.nextNode()) {
    const t = tw.currentNode;
    const p = t.parentElement;
    if (!t.textContent.trim() || !p || hidden(p)) continue;
    const box = p.closest(BOX);
    if (!box || !shown(box)) continue;
    let scroller = false;  // text inside a box of its own that scrolls or clips it (the install command) is fine
    for (let e = p; e && e !== box; e = e.parentElement) if (getComputedStyle(e).overflowX !== 'visible') scroller = true;
    if (scroller) continue;
    const br = box.getBoundingClientRect(), cs = getComputedStyle(box);
    const left = br.left + parseFloat(cs.borderLeftWidth) + parseFloat(cs.paddingLeft) - 1.5;
    const right = br.right - parseFloat(cs.borderRightWidth) - parseFloat(cs.paddingRight) + 1.5;
    const rg = document.createRange();
    rg.selectNodeContents(t);
    for (const r of rg.getClientRects()) {
      if (r.width && (r.right > right || r.left < left)) {
        const key = name(box) + '|' + t.textContent.trim().slice(0, 40);
        if (!seen.has(key)) {
          seen.add(key);
          out.spill.push(`${name(box)}: "${t.textContent.trim().slice(0, 50)}" sticks out by ` +
                         `${Math.round(Math.max(r.right - right, left - r.left))}px`);
        }
        break;
      }
    }
  }

  // A word alone on the last line: a failure on buttons, a note on headings and questions
  for (const el of document.querySelectorAll('.btn, .store-link, .top .langs-btn')) {
    if (shown(el) && !hidden(el)) { const w = lone(el); if (w) out.lone.push(`${name(el)} "${el.textContent.trim()}" leaves "${w}" alone`); }
  }
  for (const el of document.querySelectorAll('h1, h2, h3, .faq summary > span, .link-label, .points li')) {
    if (shown(el) && !hidden(el)) { const w = lone(el, true); if (w) out.notes.push(`${name(el)} "${el.textContent.trim().slice(0, 60)}" leaves "${w}" alone`); }
  }
  return out;
}"""


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # the default 5 resets some of the browser's parallel connections


class Handler(http.server.SimpleHTTPRequestHandler):
    """A static server that answers a missing path with 404.html and status 404, as GitHub Pages does."""

    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        page = Path(self.directory) / "404.html"
        if code != 404 or not page.exists():
            return super().send_error(code, message, explain)
        body = page.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--browser", choices=["chromium", "webkit"], default="chromium",
                    help="webkit renders as Safari does (.venv/bin/python -m playwright install webkit)")
    ap.add_argument("--chromium", help="a Chromium executable, when Playwright's own build is not installed")
    ap.add_argument("--config", type=Path, default=REPO / "site" / "config.json", help="e.g. a copy with the switches on")
    ap.add_argument("--langs", help="comma-separated language codes (default: every built language)")
    ap.add_argument("--widths", default=",".join(map(str, HEIGHTS)), help="comma-separated, of " + ", ".join(map(str, HEIGHTS)))
    ap.add_argument("--schemes", default="light,dark")
    ap.add_argument("--pages", default="landing,support,privacy,404", help="privacy and 404 are English only")
    ap.add_argument("--no-shots", action="store_true", help="run the checks without saving screenshots")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    tmp = Path(tempfile.mkdtemp(prefix="fh-site-shots-"))
    site = tmp / "site"
    subprocess.run([sys.executable, str(REPO / "site" / "build.py"), "--out", str(site), "--config", str(a.config)],
                   check=True)
    order = [code for code, *_ in LANGS]  # the generator's order: English first
    built = [c for c in order if (site / ("" if c == "en" else c) / "index.html").exists()]
    langs = a.langs.split(",") if a.langs else built
    widths = [int(w) for w in a.widths.split(",")]
    kinds = a.pages.split(",")

    server = Server(("127.0.0.1", 0), functools.partial(Handler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    paths = {"landing": "", "support": "support/", "privacy": "privacy/", "404": "no-such-page/"}
    runs = [(lang, kind, w, scheme) for lang in langs for kind in kinds if lang == "en" or kind in ("landing", "support")
            for w in widths for scheme in a.schemes.split(",")]
    problems, notes = [], []
    with sync_playwright() as p:
        browser = (p.webkit.launch() if a.browser == "webkit" else p.chromium.launch(executable_path=a.chromium))
        for lang, kind, w, scheme in runs:
            ctx = browser.new_context(viewport={"width": w, "height": HEIGHTS.get(w, 900)}, color_scheme=scheme,
                                      device_scale_factor=1)
            page = ctx.new_page()
            failed = []
            page.on("requestfailed", lambda r: failed.append(f"{r.url} ({r.failure})"))
            page.on("request", lambda r: None if r.url.startswith(base) else failed.append("outside: " + r.url))
            prefix = "" if lang == "en" or kind in ("privacy", "404") else f"{lang}/"
            page.goto(base + prefix + paths[kind], wait_until="networkidle")
            page.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager')")
            page.wait_for_load_state("networkidle")
            page.evaluate("document.fonts.ready")
            tag = f"{lang}-{kind}-{w}-{scheme}"
            r = page.evaluate(CHECKS)
            if r["overflow"] > 0:
                problems.append(f"{tag}: scrolls sideways by {r['overflow']}px")
            problems += [f"{tag}: header: {x}" for x in r["header"]]
            problems += [f"{tag}: sticks out: {x}" for x in r["spill"]]
            problems += [f"{tag}: lone word: {x}" for x in r["lone"]]
            if failed:
                problems.append(f"{tag}: requests failed: {failed}")
            notes += [f"{tag}: {x}" for x in r["notes"]]
            if not a.no_shots:
                page.screenshot(path=str(a.out / f"{tag}.png"), full_page=True)
            print(f"{'checked' if a.no_shots else 'shot'} {tag}", flush=True)
            ctx.close()
        browser.close()
    server.shutdown()
    shutil.rmtree(tmp)
    report = [f"PROBLEM {x}" for x in problems] + [f"note {x}" for x in notes]
    (a.out / "checks.txt").write_text("\n".join(report) + ("\n" if report else ""))
    for x in report:
        print(x)
    print(f"{len(runs)} pages, {len(problems)} problems, {len(notes)} notes")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
