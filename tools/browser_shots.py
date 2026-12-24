"""Makes the Browser card's picture from screenshots of the hub's live viewer: WebP in each language and scheme.

    .venv/bin/python tools/browser_shots.py --raw <folder>

The --raw folder holds one subfolder per language of the site (each site/l10n/<lang>.json), with PNG screenshots at
twice the CSS size, light and dark (`phone-handoff-light.png`, `phone-handoff-dark.png`): the hub web app's live
viewer on an iPhone upright (390 × 844 CSS px) when the assistant hands the browser over for a captcha. They become
site/assets/browser/<lang>/handoff.webp and handoff-dark.webp at the size site/build.py declares (BROWSER_PHONE),
through cwebp (libwebp, `brew install webp`) like the site's other WebP images. The screenshots show the hub's mock
shop (shop.example.net) only, never a real site. Re-run it whenever the viewer changes; the old pictures of a
language are removed first.
"""

import argparse
import shutil
import struct
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "site"))
from build import BROWSER_PHONE  # noqa: E402  (the size the pages declare)

L10N = REPO / "site" / "l10n"
OUT = REPO / "site" / "assets" / "browser"
SCENE, RAW = "phone-handoff", (780, 1688)  # the screenshot's name and size
QUALITY = 82


def png_size(path: Path) -> tuple:
    head = path.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        sys.exit(f"{path} is not a PNG")
    return struct.unpack(">II", head[16:24])


def webp_size(path: Path) -> tuple:
    """The width and height of a lossy WebP (its VP8 frame header)."""
    data = path.read_bytes()
    if data[12:16] != b"VP8 ":
        sys.exit(f"{path} is not a lossy WebP")
    w, h = struct.unpack("<HH", data[26:30])
    return w & 0x3FFF, h & 0x3FFF


def cwebp(src: Path, dst: Path, quality: int, width: int = 0) -> None:
    resize = ["-resize", str(width), "0"] if width else []
    subprocess.run(["cwebp", "-quiet", "-q", str(quality), "-m", "6", "-sharp_yuv", "-metadata", "none", *resize,
                    str(src), "-o", str(dst)], check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--raw", type=Path, required=True, help="the screenshots, <raw>/<lang>/<scene>-<light|dark>.png")
    a = ap.parse_args()
    if not shutil.which("cwebp"):
        sys.exit("cwebp is missing: brew install webp")

    total = 0
    for l10n in sorted(L10N.glob("*.json")):
        lang = l10n.stem
        shots = {theme: a.raw / lang / f"{SCENE}-{theme}.png" for theme in ("light", "dark")}
        for path in shots.values():
            if not path.exists():
                sys.exit(f"{lang}: {path} is missing")
            if png_size(path) != RAW:
                sys.exit(f"{path}: {png_size(path)}, not {RAW}")

        out = OUT / lang
        out.mkdir(parents=True, exist_ok=True)
        for old in out.glob("*.webp"):
            old.unlink()
        for theme, path in shots.items():
            dst = out / ("handoff.webp" if theme == "light" else "handoff-dark.webp")
            cwebp(path, dst, QUALITY, BROWSER_PHONE[0])
            if webp_size(dst) != BROWSER_PHONE:
                sys.exit(f"{dst}: {webp_size(dst)}, but build.py declares {BROWSER_PHONE}")
        kb = sum(f.stat().st_size for f in out.glob("*.webp")) // 1024
        total += kb
        print(f"{lang}: {len(list(out.glob('*.webp')))} pictures, {kb} KB")
    print(f"{total} KB in all")


if __name__ == "__main__":
    main()
