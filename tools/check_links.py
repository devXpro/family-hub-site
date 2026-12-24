"""Checks that every internal link and asset of a built site resolves. Python 3 standard library only.

    python3 tools/check_links.py <built folder> [--provided demo/ --provided install.sh]

Every href and src of every HTML page is resolved against the page's own path: a relative or root-relative target
must be a file in the folder (a folder means its index.html), and a #fragment must be an id in the target page.
--provided names paths that publish.sh adds after the build (the web demo, the installer): they are reported, not
failed. External links are listed, not fetched.
"""

import argparse
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urlsplit


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        for key in ("href", "src"):
            if a.get(key) and not (tag == "link" and a.get("rel") in ("canonical", "alternate")) \
                    and not (tag == "meta"):
                self.refs.append(a[key])
        if a.get("srcset"):  # candidates "url [descriptor]", comma-separated
            self.refs += [c.split()[0] for c in a["srcset"].split(",") if c.strip()]


def parse(path: Path) -> Page:
    p = Page()
    p.feed(path.read_text())
    return p


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--provided", action="append", default=[], help="a site path that publish.sh adds")
    a = ap.parse_args()
    root = a.root.resolve()
    pages = {p: parse(p) for p in root.rglob("*.html")}
    bad, external, provided, checked = [], set(), set(), 0
    for page, parsed in pages.items():
        for ref in parsed.refs:
            parts = urlsplit(ref)
            if parts.scheme in ("http", "https", "mailto"):
                external.add(ref)
                continue
            target_ref, frag = urldefrag(ref)
            target_ref = urlsplit(target_ref).path  # a ?query picks a state of the page (the web demo's data set)
            if not target_ref:
                target = page
            elif target_ref.startswith("/"):
                target = root / unquote(target_ref.lstrip("/"))
            else:
                target = (page.parent / unquote(target_ref)).resolve()
            rel = target.relative_to(root).as_posix() if target.is_relative_to(root) else None
            if rel is None:
                bad.append((page, ref, "leaves the site"))
                continue
            if target.is_dir() or target_ref.endswith("/"):
                target = target / "index.html"
            checked += 1
            if not target.exists():
                if any(rel == p.rstrip("/") or rel.startswith(p) for p in a.provided):
                    provided.add(rel + ("/" if target_ref.endswith("/") else ""))
                    continue
                bad.append((page, ref, "missing"))
                continue
            if frag and target.suffix == ".html":
                ids = pages[target].ids if target in pages else parse(target).ids
                if frag not in ids:
                    bad.append((page, ref, f"no id #{frag}"))
    print(f"{len(pages)} pages, {checked} internal links and assets checked")
    for p in sorted(provided):
        print(f"  provided by publish.sh: /{p}")
    print(f"{len(external)} external links (not fetched):")
    for e in sorted(external):
        print(f"  {e}")
    for page, ref, why in bad:
        print(f"BROKEN {page.relative_to(root)}: {ref} ({why})")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
