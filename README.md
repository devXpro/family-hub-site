# Family Hub website

The source of https://familyhub.devxpro.net: what [Family Hub](https://github.com/devXpro/family-hub) is, how it
works, how to run your own hub and how to try it, plus the privacy policy and the support page of the Family Hub AI
app for iPhone and Apple Watch.

It lives apart from the hub's repository because it names particular modules, and the hub stays module-agnostic.

## How it is built

A small generator in Python 3 (3.12 or later, standard library only) writes static HTML and copies one stylesheet and
the images. No frameworks, no JavaScript, no web fonts, no trackers, no requests to other sites.

| Path | What |
|---|---|
| `site/build.py` | the generator |
| `site/config.json` | links and switches: the App Store badge, the install command, the module catalog, the contact e-mail |
| `site/l10n/<lang>.json` | the texts of the landing and support pages, one file per language |
| `site/content/privacy.json`, `privacy-android.json`, `delete-account.json` | the privacy policy of the iPhone app, the Android app's and the account deletion page (English only) |
| `site/assets/` | `site.css`, the app icon (`favicon.ico`, which the build puts at the root, and PNGs), Apple's App Store badges, the module icons, the hero's screenshots, the Browser card's picture (`browser/<lang>/`), the App Store gallery (`gallery/<lang>/`), the link preview (`og-image.jpg`) |
| `tools/gallery.py` | makes the App Store gallery from the App Store screenshots (standard library and `cwebp`) |
| `tools/browser_shots.py` | makes the Browser card's picture from screenshots of the hub's live viewer (standard library and `cwebp`) |
| `tools/check_links.py` | checks that every internal link, anchor and asset of a build resolves (standard library) |
| `tools/shots.py` | Playwright screenshots of every page in every language at five widths, light and dark, with layout checks |
| `publish.sh` | builds into `docs/`, adds the web demo and the installer, commits and pushes (see Publishing) |

```sh
python3 -m venv .venv
.venv/bin/python site/build.py --out build            # wipes and writes build/
.venv/bin/python -m http.server -d build 8000          # http://localhost:8000/
.venv/bin/python tools/check_links.py build --provided demo/
```

The build prints which languages it built, which it skipped, which keys fell back to English and the state of the
two switches.

The landing page's screenshots are the app's App Store gallery in the page's language, with the Browser's live
screen second: eleven cards in a row that scrolls sideways. `tools/gallery.py` makes them from the cards (1320 × 2868
PNG) and their captions: WebP copies at 660 × 1434 and at the full 1320 × 2868 (`NN-2x.webp`, which only phones with
3x screens take, through `srcset`) with `cwebp` (`brew install webp`), and each card's headline as its alt text
(`screens.cards` in the l10n files). The ten App Store cards are family-hub-appstore's `final8-<lang>`; the Browser's
card is rendered by the same renderer (its `tools/shots/gallery.py`) with the second card's layout over its land,
mirrored, around the hub viewer's hand-off screen (below) under an iPhone status bar. The folder given to `--images`
holds all eleven in order, and the captions file the eleven captions. Run it again whenever the gallery changes:

```sh
.venv/bin/python tools/gallery.py --images '<shots>/final-{lang}' --captions '<shots>/captions-{lang}.json'
```

The catalog of services (Services you can add, right after How it works) features one module, `"feature": true` in
`config.json`: the Browser, with `id="browser"`, which the hero's first line links to (`hero.new`). Its card takes the
whole row: its name and line, its six points (`modules.feature.points`), the live screen on an iPhone (a link to it
in the web demo), what it needs (`modules.feature.needs`) and a button to the demo; on a phone the iPhone comes right
after the line and the button last. The picture is the hub web app's own live viewer from its mock build (family-hub
`web`: `npm run build:mock`, then `/live/browser/l-0123456789abcdef?mock=live&live=handoff`, the app's language and
theme in `localStorage` `fh.lang` and `fh.theme`) in a headless browser at 390 × 844 and twice the CSS size, with the
mock's frame swapped in the browser for the mock shop's cart under a captcha (shop.example.net, never a real site) and
the title unclipped from its start in Arabic. `tools/browser_shots.py` turns those screenshots into WebP:

```sh
.venv/bin/python tools/browser_shots.py --raw '<shots>'     # <shots>/<lang>/phone-handoff-<light|dark>.png
```

### Pages

| Path | Page |
|---|---|
| `/` and `/<lang>/` | the landing page: hero, screenshots, how it works, services (the Browser featured), features, run your own, try it, FAQ |
| `/support/` and `/<lang>/support/` | support: GitHub issues, private security reports, the hub's administrator, a short FAQ |
| `/privacy/` | the privacy policy of the iPhone app, English only |
| `/privacy/android/` | the privacy policy of the Android app, English only; a draft with `**TODO` notes, not linked from any page yet |
| `/delete-account/` | how to delete an account, for Google Play's "delete account" URL, English only; a draft like the one above |
| `/demo/` | the hub's web demo, built in the family-hub repo and copied in by `publish.sh`; the pages link to it with its data set, `?mock=demo` (a family's hub) or `?mock=live` (the Browser tab and its screen), which the demo keeps for the browser tab until another one is asked for |
| `/install.sh` | the one-command installer, built in the family-hub repo and copied in by `publish.sh` |
| `/modules.txt` | the official-modules list the installer offers: `config.json`'s public modules, one allowlist entry (`github.com/<owner>/<repo>@main # <name>`) per line; a module marked `publicSoon` stays out, and so does one marked `"installer": false` (the browser: too heavy for a default install, it is added from the hub's Admin page) |
| `/404.html` | the page GitHub Pages serves for any missing path: Page not found in English and a line in each other language that leads to its home page (`notFound` in the l10n files); its links start at the root |
| `/favicon.ico` | the app icon at 16, 32 and 48 px; the pages also declare PNG icons of 192 and 512 px |

Colours are the hub web app's tokens (family-hub `docs/DESIGN.md` §3.1, MCP Gatekeeper
`ui/src/styles/tokens.css`): accent `#0066CC` in light, `#0A84FF` in dark, the system font stack; light and dark
follow `prefers-color-scheme`. The accent as text (links, tinted buttons) is a darker `#005BB8` in light mode, at least
4.5:1 on the hero's blue haze; fills keep `#0066CC`. The stylesheet uses logical properties only, so right-to-left
pages need no rules of their own beyond flipping the diagram's arrows. There is no JavaScript: the language menu is
an HTML popover (it closes on Esc and on a tap outside), the FAQ is `<details>`.

The link preview (`og:image`, `assets/og-image.jpg`, 1200 × 630) is the app icon and the name over the night landscape
of the App Store gallery's first four backgrounds, rendered in a headless browser: it has no words of any language, so
one image serves every page; its alt text is `meta.imageAlt`.

### Switches (`site/config.json`)

- `appStore.live`: `false` hides the App Store badge (and the Smart App Banner) and says "Coming soon to the App
  Store"; set it to `true` once the app is live at `appStore.url`. Then the hero shows the badge with a line about
  the app under it (`hero.appLine`), Try it links to the App Store in words (`try.appLink`), the Smart App Banner is
  on and the JSON-LD names the app as a `MobileApplication`.
- `install.live`: `false` leaves the one-command install out: the install card leads to the install guide; `true`
  shows the command as the way to install, with the guide under it, and `publish.sh` then refuses to run without
  `--installer`.
- `modules`: the catalog's order, repositories and icons (`site/assets/modules/`); `publicSoon` marks a repository
  that is not public yet, `new` gives a card the New pill, `feature` makes it the catalog's featured card (one
  module: its points and needs are `modules.feature` in the l10n files, its picture `browser/<lang>/handoff.webp`), and
  `"installer": false` keeps a module out of `/modules.txt`. Their names and lines are in the l10n files.

## Languages

The site is built for 14 languages: en ru uk pl de es fr it pt-BR nl tr ar zh-Hans zh-Hant. English is at the root,
every other language at `/<lang>/`. All 14 files exist.

- A language is built when `site/l10n/<lang>.json` exists; otherwise it is skipped, and it is missing from the
  language switcher and from `hreflang`. The switcher shows once two languages are built.
- A file may be partial: every key it lacks falls back to English, and the build lists those keys. Keys that
  `en.json` does not have are listed and ignored.
- Each file carries `langName`, the language's own name for the language menu, and `langShort`, the shorter one on
  its button (Português for Português (Brasil)).
- The privacy policy is English only: the other languages' footer link says so (`common.privacy`) and has
  `hreflang="en"`.
- Arabic is right to left: the pages get `dir="rtl"`.
- Texts may use a small markup: `**bold**`, `` `code` `` and `[words](@name)`, where `@name` is one of the links
  that `build.py` defines (`@installDoc`, `@contract`, `@demo`, `@mail` for the contact e-mail, …), or
  `[words](https://…)`.
- A short Chinese label breaks only where a zero-width space marks the phrase boundary (`how.link1`).
- Meta descriptions stay at 155 characters or fewer, titles at 60.
- The Apple badge for every language is in `site/assets/badges/`; the build copies those of the built languages.
  Apple's rules, as the site follows them: one badge per page (the hero's), at least 40 px high (it is 50, each
  badge as wide as its viewBox makes it), Apple's credit line in the footer (`common.trademarks`, translated, the
  marks not). Apple has no Ukrainian or Arabic badge: those files are copies of the English one, which the build
  notices, so their alt text is the English one, marked `lang="en"`.

## Checking

```sh
.venv/bin/pip install -r tools/requirements.txt
.venv/bin/python tools/shots.py --out <folder>     # add --chromium <path> without Playwright's own browser
```

`tools/shots.py` builds the site in a temporary folder, serves it (a missing path gets `404.html`, as on GitHub
Pages) and takes full-page screenshots of every language's landing and support pages, the privacy policy and the
404 page, at 1440, 1024, 768, 390 and 360 px wide, light and dark: 300 pages, about four minutes. `--langs`,
`--widths`, `--schemes` and `--pages` pick a part, `--no-shots` only checks, and `--browser webkit` renders as Safari
does (`.venv/bin/python -m playwright install webkit` first). It fails when a page scrolls sideways,
when the header does not fit on one line (the nav, the brand, GitHub or the language button wraps, or the section
links need more room), when a text sticks out of its box, when a button leaves a single word alone on its last
line, or when a request fails or leaves the local server; headings and FAQ questions with a word alone on a short
last line are notes. Everything it finds is in `<out>/checks.txt` too.

## Publishing

GitHub Pages serves **`main:/docs`** of the public repo `devXpro/family-hub-site`, with the custom domain
`familyhub.devxpro.net`. `docs/` holds the built site and nothing else; the generator and the texts stay outside it.
One branch keeps the source and what is served side by side, so a review of a publish commit shows exactly what
goes live, and Pages needs no workflow and no Actions minutes.

```sh
./publish.sh --demo <web demo build> [--installer <install.sh>] [--no-push]
```

It refuses to run with uncommitted changes outside `docs/`, then builds into `docs/` (the generator wipes it
first), copies the web demo to `docs/demo/` and the installer to `docs/install.sh`, writes `CNAME` and `.nojekyll`,
checks the links, commits `docs/` and pushes `main`. The first run creates the public repo with `gh`, turns Pages on
for `main:/docs` and sets the domain; DNS (a `CNAME` record to `devxpro.github.io`) and enforcing HTTPS are steps of
their own, printed at the end. `--no-push` stops after the check, with nothing committed.

## Where the facts come from

Every claim on the site follows the hub's own documents, so change them together: family-hub `README.md`,
`docs/INSTALL.md`, `docs/SECURITY.md`, `docs/PUSH.md`, `docs/CONTRACT.md`, `ios/README.md`, and the READMEs of the
modules.

## License

[MIT](LICENSE), except the App Store badges in `site/assets/badges/`, which are Apple's artwork, used as Apple's
marketing guidelines allow, and the module icons, which come from the modules' own repositories.
