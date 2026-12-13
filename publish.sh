#!/bin/bash
# Publishes the Family Hub website: builds it into docs/, adds the web demo (/demo/) and the installer (/install.sh),
# writes CNAME and .nojekyll, checks every internal link, commits docs/ and pushes main to GitHub, where Pages serves
# main:/docs at https://familyhub.devxpro.net. The first run creates the public repo devXpro/family-hub-site and
# turns Pages on; later runs only push.
#
#   ./publish.sh --demo <web demo build folder> [--installer <install.sh>] [--no-push]
#
# --demo        the web demo, built for the /demo/ base path (family-hub web: the demo build); required
# --installer   the one-command installer; required while "install.live" is true in site/config.json
# --no-push     build into docs/ and check it, then stop: nothing is committed or pushed
#
# Needs the venv (python3 -m venv .venv) and, to push, gh signed in to an account that may create the repo.
set -euo pipefail

REPO=devXpro/family-hub-site
DOMAIN=familyhub.devxpro.net
ROOT="$(cd "$(dirname "$0")" && pwd)"
PY="$ROOT/.venv/bin/python3"

die() { echo "publish: $*" >&2; exit 1; }

demo="" installer="" push=1
while [ $# -gt 0 ]; do
  case "$1" in
    --demo) demo="${2:-}"; shift 2 ;;
    --installer) installer="${2:-}"; shift 2 ;;
    --no-push) push=0; shift ;;
    *) die "unknown argument: $1 (see the top of this script)" ;;
  esac
done

[ -x "$PY" ] || die "no venv: run python3 -m venv .venv first"
[ -n "$demo" ] || die "--demo <folder> is required: the site links to /demo/"
[ -f "$demo/index.html" ] || die "$demo has no index.html: is it the web demo build?"
install_live="$("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1]))["install"]["live"])' "$ROOT/site/config.json")"
if [ "$install_live" = "True" ] && [ -z "$installer" ]; then
  die "install.live is true in site/config.json: pass --installer <install.sh>"
fi
if [ -n "$installer" ]; then
  [ -f "$installer" ] || die "no such installer: $installer"
  head -n 1 "$installer" | grep -q '^#!' || die "$installer does not start with #!: is it the installer?"
fi
if [ -n "$(git -C "$ROOT" status --porcelain -- . ':!docs')" ]; then
  die "commit or drop the changes outside docs/ first: the publish commit holds docs/ only"
fi

"$PY" "$ROOT/site/build.py" --out "$ROOT/docs"
cp -R "$demo" "$ROOT/docs/demo"
if [ -n "$installer" ]; then
  cp "$installer" "$ROOT/docs/install.sh"
fi
printf '%s\n' "$DOMAIN" > "$ROOT/docs/CNAME"
: > "$ROOT/docs/.nojekyll"
provided=()
[ -n "$installer" ] || provided=(--provided install.sh)
"$PY" "$ROOT/tools/check_links.py" "$ROOT/docs" ${provided[@]+"${provided[@]}"}

if [ "$push" = 0 ]; then
  echo "built into docs/ (not committed, not pushed). Serve it with: $PY -m http.server -d docs 8000"
  exit 0
fi

git -C "$ROOT" add -A docs
if git -C "$ROOT" diff --cached --quiet; then
  echo "docs/ is unchanged: nothing to commit"
else
  git -C "$ROOT" commit -q -m "Publish the site"
fi

if git -C "$ROOT" remote get-url origin > /dev/null 2>&1; then
  git -C "$ROOT" push origin main
else
  gh repo create "$REPO" --public --source "$ROOT" --remote origin --push \
    --description "The Family Hub website: what it is, how to run your own hub, privacy and support" \
    --homepage "https://$DOMAIN"
  gh api -X POST "repos/$REPO/pages" -f "source[branch]=main" -f "source[path]=/docs" > /dev/null
  gh api -X PUT "repos/$REPO/pages" -f "cname=$DOMAIN" > /dev/null
  echo "Pages is on for main:/docs with the domain $DOMAIN."
  echo "Point DNS at GitHub Pages (a CNAME record $DOMAIN -> devxpro.github.io), wait for the certificate, then:"
  echo "  gh api -X PUT repos/$REPO/pages -F https_enforced=true"
fi
echo "published: https://$DOMAIN/ (Pages needs a minute or two to deploy)"
