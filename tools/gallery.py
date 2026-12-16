"""Makes the landing page's App Store gallery from the App Store screenshots: the cards as WebP and their alt texts.

    .venv/bin/python tools/gallery.py --images '<shots>/final-{lang}' --captions '<shots>/captions-{lang}.json'

For every language of the site (each site/l10n/<lang>.json; {lang} in both arguments stands for its code), the PNG
cards of the --images folder, in name order (01.png … 10.png, 1320 × 2868), become
site/assets/gallery/<lang>/01.webp … at 660 × 1434, twice a 330 px wide card, and 01-2x.webp … at their full
1320 × 2868 for phones with 3x screens (the page's srcset), through cwebp (libwebp, `brew install webp`) like the
site's other WebP images. A card's headline, the "title" of its entry in the --captions
file (a JSON list, one entry per card, in the same order) without the {…} highlight marks and the line breaks, becomes
its alt text: "screens.cards" in the language's l10n file. Re-run it whenever the gallery changes; the old cards of a
language are removed first.
"""

import argparse
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
L10N = REPO / "site" / "l10n"
OUT = REPO / "site" / "assets" / "gallery"
SOURCE = (1320, 2868)  # the App Store's 6.9-inch iPhone size
SIZE = (660, 1434)  # site/build.py writes these as the cards' width and height
QUALITY = 90  # about 45 to 100 KB a card
QUALITY_2X = 75  # the full-size copies: about 100 KB a card, as sharp as 90 once a 3x screen scales them down
CJK_PUNCT = "，。、？！：；"  # a line break right after one of these joins without a space


def plain(title: str) -> str:
    """A headline as one line of plain text: no {highlight} braces, a space for each line break."""
    text = re.sub(r"[{}]", "", title)
    text = re.sub(f"(?<=[{CJK_PUNCT}])\n", "", text)
    return text.replace("\n", " ").strip()


def png_size(path: Path) -> tuple:
    head = path.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        sys.exit(f"{path} is not a PNG")
    return struct.unpack(">II", head[16:24])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--images", required=True, help="a language's folder of PNG cards, {lang} for its code")
    ap.add_argument("--captions", required=True, help="a language's captions file, {lang} for its code")
    a = ap.parse_args()
    if not shutil.which("cwebp"):
        sys.exit("cwebp is missing: brew install webp")

    for l10n in sorted(L10N.glob("*.json")):
        lang = l10n.stem
        cards = sorted(Path(a.images.format(lang=lang)).glob("*.png"))
        titles = [plain(x["title"]) for x in json.loads(Path(a.captions.format(lang=lang)).read_text())]
        if not cards or len(cards) != len(titles):
            sys.exit(f"{lang}: {len(cards)} cards and {len(titles)} captions")
        for card in cards:
            if png_size(card) != SOURCE:
                sys.exit(f"{card}: {png_size(card)}, not {SOURCE}")

        out = OUT / lang
        out.mkdir(parents=True, exist_ok=True)
        for old in out.glob("*.webp"):
            old.unlink()
        for i, card in enumerate(cards, 1):
            subprocess.run(["cwebp", "-quiet", "-q", str(QUALITY), "-m", "6", "-sharp_yuv", "-metadata", "none",
                            "-resize", str(SIZE[0]), str(SIZE[1]), str(card), "-o", str(out / f"{i:02}.webp")],
                           check=True)
            subprocess.run(["cwebp", "-quiet", "-q", str(QUALITY_2X), "-m", "6", "-sharp_yuv", "-metadata", "none",
                            str(card), "-o", str(out / f"{i:02}-2x.webp")], check=True)

        texts = json.loads(l10n.read_text())
        texts["screens"]["cards"] = titles
        l10n.write_text(json.dumps(texts, ensure_ascii=False, indent=2) + "\n")
        kb = [f.stat().st_size // 1024 for f in sorted(out.glob("[0-9][0-9].webp"))]
        kb2 = [f.stat().st_size // 1024 for f in sorted(out.glob("*-2x.webp"))]
        print(f"{lang}: {len(kb)} cards, {min(kb)} to {max(kb)} KB, {sum(kb)} KB in all; full size {sum(kb2)} KB")


if __name__ == "__main__":
    main()
