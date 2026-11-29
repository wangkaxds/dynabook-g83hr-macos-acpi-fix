#!/bin/bash
# Publish this repository to GitHub as a PUBLIC repo.
#
# Requires a token with `repo` scope in GH_TOKEN (never commit it):
#   export GH_TOKEN=github_pat_...
#   ./scripts/publish.sh
#
# The token is NOT written to .git/config or to disk. It is passed to git via
# an ephemeral credential helper in the environment.
set -euo pipefail

OWNER="${GH_OWNER:-}"
REPO="dynabook-g83hr-macos-acpi-fix"
DESC="macOS/OpenCore adaptation and extensive hardware research for the ACPI GPE 0x6F interrupt storm on Dynabook G83/HR, based on the G83/HS upstream mitigation."
API="https://api.github.com"

if [ -z "${GH_TOKEN:-}" ]; then
  if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    echo "using GitHub CLI authentication"
    if gh repo view "$REPO" >/dev/null 2>&1; then
      echo "repository already exists; refusing to overwrite"; exit 2
    fi
    gh repo create "$REPO" --public --source=. --remote=origin --push \
      --description "$DESC"
    git push origin --tags
    gh repo view "$REPO" --json visibility,url,defaultBranchRef
    exit 0
  fi
  echo "No GitHub authentication found."
  echo "Option A: install gh, run 'gh auth login', then re-run this script."
  echo "Option B: create a fine-grained token (Administration: write, Contents: write)"
  echo "          and run: export GH_TOKEN=...; ./scripts/publish.sh"
  exit 1
fi

api() { curl -sS -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" "$@"; }

LOGIN=$(api "$API/user" | python3 -c 'import sys,json; print(json.load(sys.stdin)["login"])')
[ -n "$LOGIN" ] || { echo "could not read GitHub login"; exit 1; }
echo "authenticated as: $LOGIN"

if [ -n "$OWNER" ] && [ "$OWNER" != "$LOGIN" ]; then
  echo "GH_OWNER=$OWNER differs from the token login ($LOGIN); refusing"; exit 1
fi

CODE=$(curl -sS -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $GH_TOKEN" \
  -H "Accept: application/vnd.github+json" "$API/repos/$LOGIN/$REPO")
if [ "$CODE" = "200" ]; then
  echo "Repository already exists: https://github.com/$LOGIN/$REPO"
  echo "Refusing to overwrite or force-push. Inspect it first."
  exit 2
fi
[ "$CODE" = "404" ] || { echo "unexpected repo lookup status: $CODE"; exit 1; }

echo "creating public repository..."
api -X POST "$API/user/repos" -d "{\"name\":\"$REPO\",\"description\":\"$DESC\",\"private\":false,\"has_issues\":true,\"has_wiki\":false,\"has_projects\":false}" >/dev/null
echo "created: https://github.com/$LOGIN/$REPO"

git remote remove origin 2>/dev/null || true
git remote add origin "https://github.com/$LOGIN/$REPO.git"

echo "pushing main + tags (token via ephemeral helper)..."
git -c credential.helper='!f() { echo username=x-access-token; echo password=$GH_TOKEN; }; f' \
  push -u origin main
git -c credential.helper='!f() { echo username=x-access-token; echo password=$GH_TOKEN; }; f' \
  push origin --tags

VIS=$(api "$API/repos/$LOGIN/$REPO" | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d.get("visibility"), d.get("html_url"), d.get("default_branch"))')
echo "remote: $VIS"
echo "OK"
