"""Builds the Family Hub website into a folder of static files, ready for GitHub Pages.

    python3 site/build.py [--out build] [--l10n site/l10n] [--config site/config.json]

Python 3 standard library only. Texts come from l10n/<lang>.json (the landing and support pages) and
content/*.json (the privacy policies and the account deletion page, English only); links, the App Store badge and the install command come from
config.json. English is at the root, every other language in /<lang>/. A language without its l10n file is not built
(and not offered in the language switcher); a file that lacks some keys falls back to English for them. The build
reports both. No scripts, no trackers, no third-party requests: the pages are plain HTML and one stylesheet.
"""

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARKER = ".family-hub-site"  # written into every build folder, so --out never wipes a folder that is not ours

# code, Apple badge locale, right to left. The language's own name is "langName" in its l10n file.
LANGS = [
    ("en", "en-us", False),
    ("ru", "ru-ru", False),
    ("uk", "uk-ua", False),
    ("pl", "pl-pl", False),
    ("de", "de-de", False),
    ("es", "es-es", False),
    ("fr", "fr-fr", False),
    ("it", "it-it", False),
    ("pt-BR", "pt-br", False),
    ("nl", "nl-nl", False),
    ("tr", "tr-tr", False),
    ("ar", "ar-sa", True),
    ("zh-Hans", "zh-cn", False),
    ("zh-Hant", "zh-tw", False),
]

# Small line icons (24 × 24, stroked with currentColor), drawn for this site.
ICONS = {
    "phone": '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
    "bot": '<rect x="4.5" y="8" width="15" height="11" rx="3"/><path d="M12 8V4.5M10 4.5h4"/>'
    '<circle cx="9.5" cy="13.2" r="1.1" fill="currentColor" stroke="none"/>'
    '<circle cx="14.5" cy="13.2" r="1.1" fill="currentColor" stroke="none"/>',
    "sparkles": '<path d="M11 3.5l1.7 5 5 1.7-5 1.7-1.7 5-1.7-5-5-1.7 5-1.7z"/>'
    '<path d="M18 14.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/>',
    "globe": '<circle cx="12" cy="12" r="8.5"/>'
    '<path d="M3.5 12h17M12 3.5c2.3 2.4 3.5 5.2 3.5 8.5s-1.2 6.1-3.5 8.5c-2.3-2.4-3.5-5.2-3.5-8.5S9.7 5.9 12 3.5z"/>',
    "key": '<circle cx="8" cy="15.5" r="3.8"/><path d="M10.8 12.7 19 4.5M16 7.5l2.5 2.5M13.8 9.7l2 2"/>',
    "family": '<circle cx="9" cy="8" r="3"/><path d="M3.5 19.5c.6-3.3 2.8-5.2 5.5-5.2s4.9 1.9 5.5 5.2"/>'
    '<circle cx="17" cy="9.5" r="2.3"/><path d="M15.6 14.4c2.5-.4 4.4 1.2 4.9 4.3"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/>'
    '<path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "bell": '<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.5h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
    "code": '<path d="M8.5 7 3.5 12l5 5M15.5 7l5 5-5 5"/>',
    "blocks": '<rect x="4" y="4" width="7" height="7" rx="1.6"/><rect x="13" y="4" width="7" height="7" rx="1.6"/>'
    '<rect x="4" y="13" width="7" height="7" rx="1.6"/><rect x="13" y="13" width="7" height="7" rx="1.6"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "out": '<path d="M8 16 16 8M9.5 8H16v6.5"/>',
    "chevron": '<path d="M6 9.5l6 6 6-6"/>',
    "pointer": '<path d="M5.5 3.5l4.2 15.2 2.6-6.3 6.3-2.6z"/><path d="M12.3 12.4l5.2 5.2"/>',
    "eyeoff": '<path d="M4 4l16 16"/><path d="M9.9 5.7A9.6 9.6 0 0 1 12 5.5c6 0 9.5 6.5 9.5 6.5a15 15 0 0 1-2.9 3.6M6.4 7.4C3.9 9.2 2.5 12 2.5 12s3.5 6.5 9.5 6.5c1.6 0 3-.4 4.2-1"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
    "window": '<rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9h18"/><circle cx="6" cy="6.8" r=".6" fill="currentColor"/><circle cx="8.3" cy="6.8" r=".6" fill="currentColor"/>',
    "eye": '<path d="M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8.5 10.5V7.5a3.5 3.5 0 0 1 7 0v3"/>',
    "home": '<path d="M3.5 11 12 4l8.5 7"/><path d="M6 9.5v10h12v-10"/><path d="M10 19.5v-5h4v5"/>',
    "shield": '<path d="M12 3.5 19 6v5.5c0 4.4-3 7.8-7 9-4-1.2-7-4.6-7-9V6z"/><path d="M8.8 12.2l2.2 2.2 4.2-4.4"/>',
}

# In the order of features.items in the l10n files
FEATURE_ICONS = [("link", "purple"), ("shield", "indigo"), ("key", "blue"), ("family", "green"), ("bell", "pink"),
                 ("code", "gray")]
# The featured module's points (modules.feature.points), in their order
FEATURE_MOD_ICONS = ["pointer", "lock", "eyeoff", "phone", "home", "family"]

CARD = (660, 1434)  # the gallery's cards, as tools/gallery.py makes them; NN-2x.webp twice as large, for 3x screens
CARD_SIZES = "(min-width: 1024px) 250px, (min-width: 422px) 300px, calc((100vw - 32px) / 1.3)"  # as site.css --card
# The featured module's picture, assets/browser/<lang>/handoff.webp and handoff-dark.webp (tools/browser_shots.py): the
# browser's live screen on an iPhone when the assistant hands it over
BROWSER_PHONE = (600, 1299)
# Open Graph locales (language_TERRITORY), for og:locale and og:locale:alternate
OG_LOCALES = {"en": "en_US", "ru": "ru_RU", "uk": "uk_UA", "pl": "pl_PL", "de": "de_DE", "es": "es_ES", "fr": "fr_FR",
              "it": "it_IT", "pt-BR": "pt_BR", "nl": "nl_NL", "tr": "tr_TR", "ar": "ar_AR", "zh-Hans": "zh_CN",
              "zh-Hant": "zh_TW"}
OG_IMAGE = ("assets/og-image.jpg", 1200, 630)  # the link preview: the app icon and name over the gallery's landscape
BADGE_H = 50  # the App Store badge's height on the page, in CSS pixels (Apple's minimum is 40)


# Words that must not be split at the end of a line: a dash never starts one, and Face ID stays whole
NO_BREAK = [(" — ", "\u00a0— "), ("Face ID", "Face\u00a0ID"), ("面容 ID", "面容\u00a0ID")]


def esc(s: str) -> str:
    for a, b in NO_BREAK:
        s = s.replace(a, b)
    return html.escape(s, quote=True)


def shot(root: str, name: str, attrs: str, width: int = 0, sizes: str = "", folder: str = "shots") -> str:
    """A screenshot in assets/<folder>/ with its dark twin (`<name>-dark.webp`), chosen by the visitor's colour scheme.
    With sizes, each also has a copy twice as wide (`-2x.webp`) for sharp 2x screens; width is the 1x copy's."""
    def srcset(n: str) -> str:
        base = f"{root}assets/{folder}/{n}"
        return f"{base}.webp {width}w, {base}-2x.webp {width * 2}w" if sizes else f"{base}.webp"
    s = f' sizes="{sizes}"' if sizes else ""
    img_set = f' srcset="{srcset(name)}"{s}' if sizes else ""
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="{srcset(name + "-dark")}"{s}>'
            f'<img src="{root}assets/{folder}/{name}.webp"{img_set} {attrs}></picture>')


def icon(name: str, cls: str = "ic") -> str:
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{ICONS[name]}</svg>')


def tile(name: str, color: str) -> str:
    return f'<span class="tile tile-{color}">{icon(name)}</span>'


def md(s: str, links: dict) -> str:
    """Escapes a text and renders its small markup: **bold**, `code` and [words](@link-name or https URL)."""
    out = esc(s)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)

    def link(m: re.Match) -> str:
        target = m.group(2)
        if target.startswith("@"):
            if target[1:] not in links:
                sys.exit(f"unknown link @{target[1:]} in: {s}")
            href = links[target[1:]]
        elif target.startswith("https://"):
            href = target
        else:
            sys.exit(f"a link must be @name or https: {s}")
        return f'<a href="{esc(href)}">{m.group(1)}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, out)


def leaves(value, path: str) -> list:
    if isinstance(value, dict):
        return [x for k, v in value.items() for x in leaves(v, f"{path}.{k}".lstrip("."))]
    return [path]


def merge(base, over, path: str, missing: list, unknown: list):
    """English as the base, the language's values on top; collects the keys the language lacks or has extra."""
    if over is None or type(over) is not type(base) or (isinstance(base, list) and len(over) != len(base)):
        missing += leaves(base, path)
        return base
    if not isinstance(base, dict):
        return over
    unknown += [f"{path}.{k}".lstrip(".") for k in over if k not in base]
    return {k: merge(v, over.get(k), f"{path}.{k}".lstrip("."), missing, unknown) for k, v in base.items()}


def lang_path(code: str) -> str:
    return "" if code == "en" else f"{code}/"


class Site:
    def __init__(self, cfg: dict, langs: list, texts: dict, privacy: dict, android: dict):
        self.cfg = cfg
        self.base = cfg["baseUrl"].rstrip("/")
        self.langs = langs  # [(code, badge, rtl)] that are built, English first
        self.texts = texts  # code -> merged texts
        self.privacy = privacy
        self.android = android  # path -> content of the Android app's English-only pages (privacy, delete-account)
        repo = cfg["repo"]
        self.gh = {
            "repo": repo,
            "issues": f"{repo}/issues",
            "newIssue": f"{repo}/issues/new",
            "security": f"{repo}/security/advisories/new",
            "contract": f"{repo}/blob/main/docs/CONTRACT.md",
            "installDoc": f"{repo}/blob/main/docs/INSTALL.md",
            "backupDoc": f"{repo}/blob/main/docs/INSTALL.md#backup",
            "pushDoc": f"{repo}/blob/main/docs/PUSH.md",
            "hello": f"{repo}/tree/main/examples/hello",
            "license": f"{repo}/blob/main/LICENSE",
            "mail": f"mailto:{cfg['email']}",
        }
        self.pages = []  # site-relative paths, for the sitemap
        # Apple's badges differ in width (a longer "Download on the" in some languages): each gets its own width at
        # the one height, from its viewBox. Apple has no badge in some languages (uk, ar): their files are copies of
        # the English one, whose alt text then is English too.
        badges = HERE / "assets" / "badges"
        english = (badges / "badge-en-us.svg").read_bytes()
        self.badges = {}
        for _, loc, _ in langs:
            svg = (badges / f"badge-{loc}.svg").read_bytes()
            box = re.search(rb'viewBox="0 0 ([0-9.]+) ([0-9.]+)"', svg)
            self.badges[loc] = (round(BADGE_H * float(box[1]) / float(box[2])), svg == english and loc != "en-us")

    # -- shared parts -------------------------------------------------------------------------------------------------

    def links(self, root: str, code: str) -> dict:
        # The web demo picks its data set from ?mock= and keeps it for the tab: each link names its own, so the browser's
        # (the hub's "live" set: the Browser tab and its screen) and the family's never stand in for each other
        return {**self.gh, "demo": f"{root}demo/?mock=demo", "demoBrowser": f"{root}demo/?mock=live",
                "privacy": f"{root}privacy/", "privacyAndroid": f"{root}privacy/android/",
                "deleteAccount": f"{root}delete-account/", "support": f"{root}{lang_path(code)}support/"}

    def url(self, path: str) -> str:
        return f"{self.base}/{path}"

    def header(self, t: dict, code: str, root: str, kind: str, sections: bool) -> str:
        home = root + lang_path(code)
        nav = ""
        if sections:
            n = t["nav"]
            items = "".join(f'<li><a href="#{k}">{esc(n[k])}</a></li>' for k in ["how", "modules", "features", "run",
                                                                              "try", "faq"])
            nav = f'<nav class="sections" aria-label="{esc(n["label"])}"><ul>{items}</ul></nav>'
        return f"""<a class="skip" href="#main">{esc(t["common"]["skip"])}</a>
<header class="top">
  <div class="bar{" has-nav" if nav else ""}">
    <a class="brand" href="{home}" aria-label="{esc(t["common"]["home"])}"><img src="{root}assets/icon-64.png" alt="" width="32" height="32"><span>Family Hub</span></a>
    {nav}
    <div class="tools">
      <a class="gh" href="{self.gh["repo"]}">{esc(t["common"]["github"])}</a>
      {self.switcher(t, code, root, kind)}
    </div>
  </div>
</header>"""

    def switcher(self, t: dict, code: str, root: str, kind: str) -> str:
        if kind in ("privacy", "404") or len(self.langs) < 2:
            return ""
        suffix = "support/" if kind == "support" else ""
        items = "".join(
            f'<li><a href="{root}{lang_path(c)}{suffix}" lang="{c}" hreflang="{c}"'
            f'{" aria-current=\"page\"" if c == code else ""}>{esc(self.texts[c]["langName"])}</a></li>'
            for c, *_ in self.langs
        )
        # A popover: it closes on Esc and on a tap outside without any script (site.css has the fallback)
        return (f'<div class="langs"><button class="langs-btn" type="button" popovertarget="langs">'
                f'<span class="sr">{esc(t["common"]["language"])}: </span>{icon("globe")}<span>{esc(t["langShort"])}</span>'
                f'</button><ul class="langs-menu" id="langs" popover>{items}</ul></div>')

    def footer(self, t: dict, code: str, root: str) -> str:
        c = t["common"]
        links = self.links(root, code)
        return f"""<footer class="foot">
  <div class="wrap">
    <nav aria-label="Family Hub">
      <a href="{self.gh["repo"]}">{esc(c["github"])}</a>
      <a href="{links["privacy"]}"{"" if code == "en" else ' hreflang="en"'}>{esc(c["privacy"])}</a>
      <a href="{links["support"]}">{esc(c["support"])}</a>
      <a href="{self.gh["license"]}">{esc(c["license"])}</a>
    </nav>
    <p>{esc(c["copyright"])}</p>
    <p class="fine">{esc(c["trademarks"])}</p>
  </div>
</footer>"""

    def document(self, *, code: str, rtl: bool, root: str, path: str, title: str, description: str,
                 alternates: list, body: str, extra_head: str = "", noindex: bool = False) -> str:
        alt = ""
        if len(alternates) > 1:
            alt = "\n".join(f'<link rel="alternate" hreflang="{c}" href="{self.url(p)}">' for c, p in alternates)
            alt += f'\n<link rel="alternate" hreflang="x-default" href="{self.url(alternates[0][1])}">'
        image_alt = esc(self.texts[code]["meta"]["imageAlt"])
        locales = f'<meta property="og:locale" content="{OG_LOCALES[code]}">' + "".join(
            f'\n<meta property="og:locale:alternate" content="{OG_LOCALES[c]}">' for c, _ in alternates if c != code)
        smart = ""
        if self.cfg["appStore"]["live"]:
            smart = f'<meta name="apple-itunes-app" content="app-id={esc(self.cfg["appStore"]["id"])}">'
        if not noindex:
            self.pages.append(path)
        return f"""<!doctype html>
<html lang="{code}" dir="{"rtl" if rtl else "ltr"}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#F2F2F7" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#000000" media="(prefers-color-scheme: dark)">
{'<meta name="robots" content="noindex">' if noindex else f'<link rel="canonical" href="{self.url(path)}">'}
{alt}
{smart}
<meta property="og:type" content="website">
<meta property="og:site_name" content="Family Hub">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{self.url(path)}">
{locales}
<meta property="og:image" content="{self.url(OG_IMAGE[0])}">
<meta property="og:image:width" content="{OG_IMAGE[1]}">
<meta property="og:image:height" content="{OG_IMAGE[2]}">
<meta property="og:image:alt" content="{image_alt}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image:alt" content="{image_alt}">
<link rel="icon" href="{root}favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" href="{root}assets/icon-192.png" type="image/png" sizes="192x192">
<link rel="icon" href="{root}assets/icon-512.png" type="image/png" sizes="512x512">
<link rel="apple-touch-icon" href="{root}assets/icon-180.png">
<link rel="stylesheet" href="{root}assets/site.css">
{extra_head}
</head>
<body>
{body}
</body>
</html>
"""

    def badge(self, t: dict, badge: str, root: str) -> str:
        if not self.cfg["appStore"]["live"]:
            return f'<p class="soon-pill">{icon("phone")}<span>{esc(t["common"]["appSoon"])}</span></p>'
        width, english = self.badges[badge]
        alt = self.texts["en"]["common"]["badgeAlt"] if english else t["common"]["badgeAlt"]
        lang = ' lang="en"' if english else ""
        return (f'<a class="badge" href="{esc(self.cfg["appStore"]["url"])}"><img src="{root}assets/badges/'
                f'badge-{badge}.svg" alt="{esc(alt)}"{lang} width="{width}" height="{BADGE_H}"></a>')

    def store_link(self, t: dict, words: str) -> str:
        """The App Store as a text link: Apple's guidelines allow one badge per layout, and the hero has it."""
        return f'<a class="store-link" href="{esc(self.cfg["appStore"]["url"])}">{esc(words)} {icon("out")}</a>'

    # -- the landing page ---------------------------------------------------------------------------------------------

    def landing(self, code: str, badge: str, rtl: bool) -> str:
        t = self.texts[code]
        root = "../" if code != "en" else ""
        links = self.links(root, code)
        h, s, w, f, m, r, tr, q = (t["hero"], t["screens"], t["how"], t["features"], t["modules"], t["run"],
                                   t["try"], t["faq"])

        hero = f"""<section class="hero" aria-labelledby="hero-title">
  <div class="wrap">
    <div class="halo"><img class="app-icon" src="{root}assets/icon-256.webp" alt="" width="128" height="128"></div>
    <p class="hero-new"><a href="#browser">{esc(h["new"])}</a></p>
    <p class="eyebrow">{esc(h["eyebrow"])}</p>
    <h1 id="hero-title">{esc(h["title"])}</h1>
    <p class="lead">{md(h["lead"], links)}</p>
    <div class="ctas">
      <a class="btn btn-filled" href="{links["demo"]}">{esc(h["ctaDemo"])}</a>
      <a class="btn btn-tinted" href="#run">{esc(h["ctaRun"])}</a>
    </div>
    {self.badge(t, badge, root)}
    <p class="app-line">{md(h["appLine"], links)}</p>
  </div>
  <div class="stage" role="group" aria-label="{esc(h["stageLabel"])}">
    {shot(root, "web-list", f'class="web" alt="{esc(h["webAlt"])}" width="1440" height="900" fetchpriority="high"',
          1440, "(min-width: 1040px) 859px, (min-width: 600px) calc(88vw - 36px), calc(100vw - 40px)")}
    {shot(root, "app-list", f'class="phone" alt="{esc(h["appAlt"])}" width="600" height="1305"')}
  </div>
</section>"""

        # The App Store gallery of the page's language (tools/gallery.py), each card's headline as its alt text.
        # Full-size copies for 3x phones; the cards past the first screenful wait for everything else
        gallery = f"{root}assets/gallery/{code}"
        cards = "".join(
            f'<li><img src="{gallery}/{i:02}.webp" srcset="{gallery}/{i:02}.webp {CARD[0]}w, '
            f'{gallery}/{i:02}-2x.webp {CARD[0] * 2}w" sizes="{CARD_SIZES}" alt="{esc(alt)}" width="{CARD[0]}" '
            f'height="{CARD[1]}" loading="lazy"{" fetchpriority=\"low\"" if i >= 4 else ""}></li>'
            for i, alt in enumerate(s["cards"], 1)
        )
        screens = f"""<section class="screens" aria-labelledby="screens-title">
  <div class="wrap">
    <h2 id="screens-title">{esc(s["label"])}</h2>
  </div>
  <div class="reel"><div class="gallery" role="region" tabindex="0" aria-label="{esc(s["label"])}"><ul>{cards}</ul></div></div>
</section>"""

        def node(ic: str, color: str, name: str, sub: str = "", img: str = "") -> str:
            mark = (f'<img class="tile" src="{root}assets/modules/{img}" alt="" width="40" height="40">' if img
                    else tile(ic, color))
            subline = f"<small>{esc(sub)}</small>" if sub else ""
            return f'<li class="node">{mark}<span><strong>{esc(name)}</strong>{subline}</span></li>'

        mods = {x["id"]: x for x in self.cfg["modules"]}
        names = m["items"]
        arrow = '<span class="line" aria-hidden="true"></span>'
        points = "".join(f"<li>{icon('check')}{esc(p)}</li>" for p in w["hubPoints"])
        steps = "".join(f'<li><span class="num" aria-hidden="true">{i}</span><h3>{esc(a)}</h3><p>{md(b, links)}</p></li>'
                        for i, (a, b) in enumerate(w["steps"], 1))
        how = f"""<section id="how" class="how" aria-labelledby="how-title">
  <div class="wrap">
    <h2 id="how-title">{esc(w["title"])}</h2>
    <p class="sub">{md(w["lead"], links)}</p>
    <figure class="flow" aria-label="{esc(w["diagramLabel"])}">
      <div class="col">
        <p class="col-title">{esc(w["you"])}</p>
        <ul class="nodes">
          {node("phone", "blue", w["app"], w["appSub"])}
          {node("bot", "green", w["chatgpt"])}
          {node("sparkles", "orange", w["claude"])}
          {node("window", "gray", w["browser"], w["browserSub"])}
        </ul>
      </div>
      <div class="link">{arrow}<span class="link-label">{esc(w["link1"])}</span></div>
      <div class="hub">
        <img src="{root}assets/icon-256.webp" alt="" width="72" height="72">
        <p class="hub-title">{esc(w["hub"])}</p>
        <p class="hub-sub">{esc(w["hubSub"])}</p>
        <ul class="points">{points}</ul>
      </div>
      <div class="link">{arrow}<span class="link-label">{esc(w["link2"])}</span></div>
      <div class="col">
        <p class="col-title">{esc(w["services"])} <small>{esc(w["servicesSub"])}</small></p>
        <ul class="nodes">
          {node("", "", names["browser"][0], img=mods["browser"]["icon"])}
          {node("", "", names["reminders"][0], img=mods["reminders"]["icon"])}
          {node("", "", names["vault"][0], img=mods["vault"]["icon"])}
          {node("plus", "gray", w["yourOwn"])}
        </ul>
      </div>
    </figure>
    <ol class="steps">{steps}</ol>
  </div>
</section>"""

        cards = "".join(f'<li class="card">{tile(ic, col)}<h3>{esc(a)}</h3><p>{md(b, links)}</p></li>'
                        for (ic, col), (a, b) in zip(FEATURE_ICONS, f["items"]))
        features = f"""<section id="features" aria-labelledby="features-title">
  <div class="wrap">
    <h2 id="features-title">{esc(f["title"])}</h2>
    <ul class="grid features">{cards}</ul>
  </div>
</section>"""

        # The catalog. The featured module (the browser, "feature" in config.json, id="browser" for the hero's link)
        # takes the whole row: its line, the live screen on an iPhone
        # (a link to it in the web demo), its points, what it needs and the demo button. Its name and Source lead to
        # the code; the other cards are one link each. The last card, Write your own, fills its row.
        mod_cards = []
        for x in self.cfg["modules"]:
            name, line = names[x["id"]]
            mark = (f'<img class="mod-icon" src="{root}assets/modules/{x["icon"]}" alt="" width="56" height="56">'
                    if x.get("icon") else f'<span class="mod-icon tile tile-indigo">{icon("blocks")}</span>')
            soon = (f'<span class="pill">{esc(m["publicSoon"])}</span>' if x.get("publicSoon") else
                    f'<span class="pill pill-new">{esc(m["new"])}</span>' if x.get("new") else "")
            if not x.get("feature"):
                mod_cards.append(
                    f'<li class="card mod">{mark}<h3><a class="stretch" href="{esc(x["repo"])}">{esc(name)}</a>{soon}</h3>'
                    f'<p>{md(line, links)}</p><span class="src" aria-hidden="true">{esc(m["source"])} {icon("out")}</span></li>')
                continue
            fm = m["feature"]
            points = "".join(f"<li>{icon(ic)}<span>{md(p, links)}</span></li>"
                             for ic, p in zip(FEATURE_MOD_ICONS, fm["points"]))
            phone = shot(root, "handoff", f'alt="{esc(fm["shotAlt"])}" width="{BROWSER_PHONE[0]}" '
                         f'height="{BROWSER_PHONE[1]}" loading="lazy"', folder=f"browser/{code}")
            mod_cards.append(
                f'<li id="browser" class="card mod mod-feature"><div class="mf-head">{mark}'
                f'<h3><a href="{esc(x["repo"])}">{esc(name)}</a>{soon}</h3><p class="mf-hook">{md(line, links)}</p></div>'
                f'<a class="mf-shot" href="{links["demoBrowser"]}">{phone}</a>'
                f'<ul class="mf-points">{points}</ul><p class="mf-needs">{md(fm["needs"], links)}</p>'
                f'<p class="mf-foot"><a class="btn btn-filled mf-demo" href="{links["demoBrowser"]}">{esc(fm["demo"])}</a>'
                f'<a class="src" href="{esc(x["repo"])}">{esc(m["source"])} {icon("out")}</a></p></li>'
            )
        # Write your own fills its row, in two columns and in three (the featured card takes a row of its own)
        feat = sum(1 for x in self.cfg["modules"] if x.get("feature"))
        others = len(self.cfg["modules"]) - feat
        spans = [f"own{cols}-{cols - ((cols * feat + others) % cols)}" for cols in (2, 3)]
        mod_cards.append(
            f'<li class="card mod own {" ".join(spans)}"><span class="mod-icon tile tile-gray">{icon("plus")}</span>'
            f'<h3><a class="stretch" href="{self.gh["contract"]}">{esc(m["ownTitle"])}</a></h3>'
            f'<p>{md(m["ownText"], links)}</p><span class="src" aria-hidden="true">{esc(m["ownLink"])} {icon("out")}</span></li>'
        )
        modules = f"""<section id="modules" aria-labelledby="modules-title">
  <div class="wrap">
    <h2 id="modules-title">{esc(m["title"])}</h2>
    <p class="sub">{md(m["lead"], links)}</p>
    <ul class="grid mods">{"".join(mod_cards)}</ul>
  </div>
</section>"""

        need = "".join(f"<li>{icon('check')}<span>{md(x, links)}</span></li>" for x in r["need"])
        if self.cfg["install"]["live"]:
            # The command first, on a row of its own so that it fits on one line on a desktop; the guide beside the
            # needs, for those who want to see every step
            command = f"""<div class="card wide">
        <h3>{esc(r["installTitle"])}</h3>
        <pre class="cmd" dir="ltr"><code>{esc(self.cfg["install"]["command"])}</code></pre>
        <p class="note">{md(r["installNote"], links)}</p>
      </div>"""
            install = f"""<div class="card install">
        <h3>{esc(r["manualTitle"])}</h3>
        <p>{md(r["manual"], links)}</p>
        <a class="btn btn-tinted" href="{self.gh["installDoc"]}">{esc(r["todayLink"])}</a>
      </div>"""
        else:  # until the one-command install is live, the install guide is the way in
            command = ""
            install = f"""<div class="card install">
        <h3>{esc(r["guideTitle"])}</h3>
        <p>{md(r["today"], links)}</p>
        <a class="btn btn-filled" href="{self.gh["installDoc"]}">{esc(r["todayLink"])}</a>
      </div>"""
        run = f"""<section id="run" aria-labelledby="run-title">
  <div class="wrap">
    <h2 id="run-title">{esc(r["title"])}</h2>
    <p class="sub">{md(r["lead"], links)}</p>
    <div class="split">
      {command}
      <div class="card">
        <h3>{esc(r["needTitle"])}</h3>
        <ul class="checks">{need}</ul>
      </div>
      {install}
    </div>
  </div>
</section>"""

        try_it = f"""<section id="try" aria-labelledby="try-title">
  <div class="wrap">
    <h2 id="try-title">{esc(tr["title"])}</h2>
    <p class="sub">{md(tr["lead"], links)}</p>
    <div class="split">
      <div class="card try">
        {tile("globe", "blue")}
        <h3>{esc(tr["webTitle"])}</h3>
        <p>{md(tr["webText"], links)}</p>
        <a class="btn btn-filled" href="{links["demo"]}">{esc(tr["webCta"])}</a>
      </div>
      <div class="card try">
        {tile("phone", "indigo")}
        <h3>{esc(tr["appTitle"])}</h3>
        <p>{md(tr["appText"], links)}</p>
        {self.store_link(t, tr["appLink"]) if self.cfg["appStore"]["live"] else self.badge(t, badge, root)}
      </div>
    </div>
  </div>
</section>"""

        faq = self.faq_section("faq", q["title"], q["items"], links)
        main = f'<main id="main" tabindex="-1">\n{hero}\n{screens}\n{how}\n{modules}\n{features}\n{run}\n{try_it}\n{faq}\n</main>'
        body = self.header(t, code, root, "landing", True) + "\n" + main + "\n" + self.footer(t, code, root)
        free = {"@type": "Offer", "price": "0", "priceCurrency": "USD"}
        graph = [{
            "@type": "SoftwareApplication",
            "name": "Family Hub",
            "applicationCategory": "LifestyleApplication",
            "operatingSystem": "Linux, iOS, watchOS",
            "description": t["meta"]["description"],
            "offers": free,
            "license": "https://opensource.org/licenses/MIT",
            "url": self.url(lang_path(code)),
            "image": self.url("assets/icon-512.png"),
            "inLanguage": code,
        }]
        if self.cfg["appStore"]["live"]:  # the app itself, on the App Store
            store = self.cfg["appStore"]["url"]
            graph.append({"@type": "MobileApplication", "name": "Family Hub AI", "applicationCategory":
                          "LifestyleApplication", "operatingSystem": "iOS, watchOS", "offers": free, "url": store,
                          "installUrl": store, "downloadUrl": store, "image": self.url("assets/icon-512.png")})
        jsonld = json.dumps({"@context": "https://schema.org", "@graph": graph},
                            ensure_ascii=False).replace("</", "<\\/")
        return self.document(
            code=code, rtl=rtl, root=root, path=lang_path(code), title=t["meta"]["title"],
            description=t["meta"]["description"], body=body,
            alternates=[(c, lang_path(c)) for c, *_ in self.langs],
            extra_head=f'<script type="application/ld+json">{jsonld}</script>',
        )

    def faq_section(self, sid: str, title: str, items: list, links: dict, narrow: bool = False) -> str:
        wrap = "wrap narrow" if narrow else "wrap"
        qa = "".join(f'<details><summary><span>{esc(a)}</span>{icon("chevron", "chev")}</summary><p>{md(b, links)}</p></details>'
                     for a, b in items)
        return f"""<section id="{sid}" aria-labelledby="{sid}-title">
  <div class="{wrap}">
    <h2 id="{sid}-title">{esc(title)}</h2>
    <div class="faq">{qa}</div>
  </div>
</section>"""

    # -- support and privacy ------------------------------------------------------------------------------------------

    def support(self, code: str, rtl: bool) -> str:
        t = self.texts[code]
        root = "../../" if code != "en" else "../"
        links = self.links(root, code)
        s = t["support"]
        main = f"""<main id="main" tabindex="-1" class="doc">
<section class="page-head">
  <div class="wrap narrow">
    <h1>{esc(s["title"])}</h1>
    <p class="lead">{md(s["lead"], links)}</p>
  </div>
</section>
<section>
  <div class="wrap narrow">
    <ul class="grid stack">
      <li class="card">{tile("code", "blue")}<h2>{esc(s["issuesTitle"])}</h2><p>{md(s["issuesText"], links)}</p>
        <a class="btn btn-filled" href="{self.gh["newIssue"]}">{esc(s["issuesCta"])}</a></li>
      <li class="card">{tile("key", "indigo")}<h2>{esc(s["securityTitle"])}</h2><p>{md(s["securityText"], links)}</p>
        <a class="btn btn-tinted" href="{self.gh["security"]}">{esc(s["securityCta"])}</a></li>
      <li class="card">{tile("family", "green")}<h2>{esc(s["hubTitle"])}</h2><p>{md(s["hubText"], links)}</p></li>
    </ul>
  </div>
</section>
{self.faq_section("questions", s["faqTitle"], s["faq"], links, narrow=True)}
</main>"""
        body = self.header(t, code, root, "support", False) + "\n" + main + "\n" + self.footer(t, code, root)
        return self.document(
            code=code, rtl=rtl, root=root, path=f"{lang_path(code)}support/", title=t["meta"]["supportTitle"],
            description=t["meta"]["supportDescription"], body=body,
            alternates=[(c, f"{lang_path(c)}support/") for c, *_ in self.langs],
        )

    def privacy_page(self) -> str:
        return self.legal_page(self.privacy, "privacy/")

    def legal_page(self, p: dict, path: str) -> str:
        """An English-only text page from a content file: the privacy policies and the account deletion page."""
        t = self.texts["en"]
        root = "../" * path.count("/")
        links = self.links(root, "en")
        parts = []
        for sec in p["sections"]:
            parts.append(f"<h2>{esc(sec['h'])}</h2>")
            if sec.get("ol"):  # the steps come first, then the notes on them
                parts.append("<ol>" + "".join(f"<li>{md(x, links)}</li>" for x in sec["ol"]) + "</ol>")
            parts += [f"<p>{md(x, links)}</p>" for x in sec.get("p", [])]
            if sec.get("ul"):
                parts.append("<ul>" + "".join(f"<li>{md(x, links)}</li>" for x in sec["ul"]) + "</ul>")
        main = f"""<main id="main" tabindex="-1" class="doc">
<section class="page-head">
  <div class="wrap narrow">
    <h1>{esc(p["title"])}</h1>
    <p class="meta">{esc(p["effective"])}</p>
  </div>
</section>
<section>
  <div class="wrap narrow">
    <article class="card prose">
      <p class="lead">{md(p["intro"], links)}</p>
      {"".join(parts)}
    </article>
  </div>
</section>
</main>"""
        body = self.header(t, "en", root, "privacy", False) + "\n" + main + "\n" + self.footer(t, "en", root)
        return self.document(code="en", rtl=False, root=root, path=path, title=p["metaTitle"],
                             description=p["description"], body=body, alternates=[])

    def not_found(self) -> str:
        """The one page GitHub Pages serves for every missing path, whatever its language: English first, then a line
        in each other language that leads to that language's home page. Its links start at the site's root."""
        t = self.texts["en"]
        n = t["notFound"]
        root = "/"
        rows = "".join(
            f'<li lang="{c}"{" dir=\"rtl\"" if rtl else ""}><span class="nf-lang">{esc(self.texts[c]["langName"])}</span>'
            f'<span>{md(self.texts[c]["notFound"]["line"], {"home": root + lang_path(c)})}</span></li>'
            for c, _, rtl in self.langs if c != "en"
        )
        main = f"""<main id="main" tabindex="-1" class="doc">
<section class="page-head">
  <div class="wrap narrow">
    <p class="eyebrow">404</p>
    <h1>{esc(n["title"])}</h1>
    <p class="lead">{md(n["line"], {"home": root})}</p>
  </div>
</section>
{f'<section><div class="wrap narrow"><ul class="nf">{rows}</ul></div></section>' if rows else ""}
</main>"""
        body = self.header(t, "en", root, "404", False) + "\n" + main + "\n" + self.footer(t, "en", root)
        return self.document(code="en", rtl=False, root=root, path="404.html", title=f'{n["title"]} · Family Hub',
                             description=n["description"], body=body, alternates=[], noindex=True)


def load_texts(l10n: Path) -> tuple[list, dict]:
    en = json.loads((l10n / "en.json").read_text())
    built, texts, skipped = [], {}, []
    for code, badge, rtl in LANGS:
        f = l10n / f"{code}.json"
        if not f.exists():
            skipped.append(code)
            continue
        missing, unknown = [], []
        texts[code] = en if code == "en" else merge(en, json.loads(f.read_text()), "", missing, unknown)
        built.append((code, badge, rtl))
        if missing:
            print(f"  {code}: {len(missing)} keys fall back to English: {', '.join(missing[:8])}"
                  f"{' …' if len(missing) > 8 else ''}")
        if unknown:
            print(f"  {code}: {len(unknown)} keys not in en.json (ignored): {', '.join(unknown[:8])}")
    print(f"languages built: {' '.join(c for c, *_ in built)}")
    if skipped:
        print(f"languages skipped (no l10n file): {' '.join(skipped)}")
    return built, texts


def prepare_out(out: Path) -> None:
    if out.exists():
        if any(out.iterdir()) and not (out / MARKER).exists():
            sys.exit(f"{out} is not empty and was not made by this build: refusing to wipe it")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / MARKER).write_text("Built by site/build.py; the folder is wiped on every build.\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=Path("build"), help="the folder to build into (wiped first)")
    ap.add_argument("--l10n", type=Path, default=HERE / "l10n", help="the folder of <lang>.json files")
    ap.add_argument("--config", type=Path, default=HERE / "config.json", help="links and switches")
    a = ap.parse_args()

    cfg = json.loads(a.config.read_text())
    langs, texts = load_texts(a.l10n)
    if not langs or langs[0][0] != "en":
        sys.exit("en.json is required")
    android = {name: json.loads((HERE / "content" / f"{name}.json").read_text())
               for name in ("privacy-android", "delete-account")}
    site = Site(cfg, langs, texts, json.loads((HERE / "content" / "privacy.json").read_text()), android)

    out = a.out
    prepare_out(out)
    for code, badge, rtl in langs:
        d = out / lang_path(code)
        (d / "support").mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(site.landing(code, badge, rtl))
        (d / "support" / "index.html").write_text(site.support(code, rtl))
    (out / "privacy").mkdir()
    (out / "privacy" / "index.html").write_text(site.privacy_page())
    for path, name in (("privacy/android/", "privacy-android"), ("delete-account/", "delete-account")):
        (out / path).mkdir(parents=True)
        (out / path / "index.html").write_text(site.legal_page(android[name], path))
    todo = sum(json.dumps(c).count("**TODO") for c in android.values())
    if todo:
        print(f"WARNING: {todo} TODO notes in the Android pages (site/content/privacy-android.json, delete-account.json): "
              "resolve them before publishing")
    (out / "404.html").write_text(site.not_found())

    shutil.copytree(HERE / "assets", out / "assets", ignore=shutil.ignore_patterns("badges", "favicon.ico", ".*"))
    shutil.copy(HERE / "assets" / "favicon.ico", out / "favicon.ico")  # browsers ask the root for it
    (out / "assets" / "badges").mkdir()
    for _, badge, _ in langs:
        shutil.copy(HERE / "assets" / "badges" / f"badge-{badge}.svg", out / "assets" / "badges")

    # The official-modules list the installer offers (family-hub docs/INSTALL.md, "The official modules"): one
    # allowlist entry per line, each module's main branch with its name. Only public repository roots: a module marked
    # publicSoon, or one that lives in a subfolder (the hello example), can't be built by a hub yet. A module marked
    # "installer": false is left out too: too heavy for a default install (the browser), it is added from Admin.
    names = {k: v[0] for k, v in texts["en"]["modules"]["items"].items()}
    entries = []
    for x in cfg["modules"]:
        repo = re.fullmatch(r"https://github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9._-]+)", x["repo"])
        if repo and not x.get("publicSoon") and x.get("installer", True):
            entries.append(f"github.com/{repo[1]}/{repo[2]}@main # {names.get(x['id'], x['id'])}\n")
    (out / "modules.txt").write_text("".join(entries))

    base = cfg["baseUrl"].rstrip("/")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /demo/\nSitemap: {base}/sitemap.xml\n")
    urls = "".join(f"<url><loc>{base}/{p}</loc></url>" for p in site.pages)
    (out / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}'
        "</urlset>\n"
    )
    flags = [f"App Store badge {'shown' if cfg['appStore']['live'] else 'hidden (appStore.live = false)'}",
             f"install command {'live' if cfg['install']['live'] else 'hidden, the install guide instead (install.live = false)'}"]
    print("; ".join(flags))
    print(f"built {len(site.pages)} pages into {out}")


if __name__ == "__main__":
    main()
