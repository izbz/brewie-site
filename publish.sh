#!/usr/bin/env bash
# Publish website/ to the public repo that GitHub Pages builds from.
#
# The site's source lives in website/ in the private Brewie repo. GitHub's free plan
# can't serve Pages from a private repo, so this pushes the committed website/ history
# (and nothing else) to a public repo, whose workflow then builds and deploys it.
#
# Usage, from anywhere in the private repo, after committing your website changes:
#   website/publish.sh
#
# Only edit the site here, not in the public repo, or the next push will be rejected.
set -euo pipefail

remote="${SITE_REMOTE:-site}"
cd "$(git rev-parse --show-toplevel)"

if ! git remote get-url "$remote" >/dev/null 2>&1; then
  echo "There's no '$remote' remote yet. Add the public repo once with:" >&2
  echo "  git remote add $remote https://github.com/<you>/<public-repo>.git" >&2
  exit 1
fi

if [ -n "$(git status --porcelain -- website)" ]; then
  echo "website/ has uncommitted changes. Only committed work is published, so commit them first." >&2
  git status --short -- website >&2
  exit 1
fi

echo "Publishing website/ from $(git rev-parse --short HEAD) to $(git remote get-url "$remote")…"
git subtree push --prefix=website "$remote" main
