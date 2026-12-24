"""Makes the browser section's pictures from screenshots of the hub's live viewer: WebP in each language and scheme.

    .venv/bin/python tools/browser_shots.py --raw <folder>

The --raw folder holds one subfolder per language of the site (each site/l10n/<lang>.json), with PNG screenshots at
twice the CSS size, light and dark (`<scene>-light.png`, `<scene>-dark.png`) of four scenes of the hub web app's live
viewer: `desk` (a computer, 1280 × 800 CSS px, watching), `phone-handoff` (an iPhone upright, 390 × 844, the assistant
hands over), `phone-watch` (upright, watching, zoomed in) and `land` (on its side, 844 × 390, watching). They become
site/assets/browser/<lang>/<scene>.webp and <scene>-dark.webp at the sizes site/build.py declares (BROWSER_DESK,
BROWSER_PHONE, BROWSER_LAND), the computer's also at its full size (`desk-2x.webp`, `desk-dark-2x.webp`), through
cwebp (libwebp, `brew install webp`) like the site's other WebP images. The screenshots show the hub's mock shop
(shop.example.net) only, never a real site. Re-run it whenever the viewer changes; the old pictures of a language are
removed first.
"""

import argparse
import shutil
import struct
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "site"))
from build import BROWSER_DESK, BROWSER_LAND, BROWSER_PHONE  # noqa: E402  (the sizes the pages declare)

L10N = REPO / "site" / "l10n"
OUT = REPO / "site" / "assets" / "browser"
# scene: (the screenshot's size, the picture's width; 2x: also kept at the full size)
SCENES = {
    "desk": ((2560, 1600), BROWSER_DESK[0], True),
    "phone-handoff": ((780, 1688), BROWSER_PHONE[0], False),
    "phone-watch": ((780, 1688), BROWSER_PHONE[0], False),
    "land": ((1688, 780), BROWSER_LAND[0], False),
}
QUALITY = 85
QUALITY_2X = 75  # the full-size copy of the computer's screen, for 2x screens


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
    declared = {"desk": BROWSER_DESK, "phone-handoff": BROWSER_PHONE, "phone-watch": BROWSER_PHONE, "land": BROWSER_LAND}

    total = 0
    for l10n in sorted(L10N.glob("*.json")):
        lang = l10n.stem
        shots = {(scene, theme): a.raw / lang / f"{scene}-{theme}.png" for scene in SCENES for theme in ("light", "dark")}
        for path in shots.values():
            if not path.exists():
                sys.exit(f"{lang}: {path} is missing")
        for (scene, _), path in shots.items():
            if png_size(path) != SCENES[scene][0]:
                sys.exit(f"{path}: {png_size(path)}, not {SCENES[scene][0]}")

        out = OUT / lang
        out.mkdir(parents=True, exist_ok=True)
        for old in out.glob("*.webp"):
            old.unlink()
        for (scene, theme), path in shots.items():
            _, width, full = SCENES[scene]
            name = scene if theme == "light" else f"{scene}-dark"
            cwebp(path, out / f"{name}.webp", QUALITY, width)
            if webp_size(out / f"{name}.webp") != declared[scene]:
                sys.exit(f"{out / name}.webp: {webp_size(out / f'{name}.webp')}, but build.py declares {declared[scene]}")
            if full:
                cwebp(path, out / f"{name}-2x.webp", QUALITY_2X)
        kb = sum(f.stat().st_size for f in out.glob("*.webp")) // 1024
        total += kb
        print(f"{lang}: {len(list(out.glob('*.webp')))} pictures, {kb} KB")
    print(f"{total} KB in all")


if __name__ == "__main__":
    main()
