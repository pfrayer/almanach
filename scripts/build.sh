#!/bin/sh
# Build the site into a directory: scripts/build.sh [OUT_DIR] (default: site).
# The one entry point for CI, the Claude Code Stop hook and pfrayer/pateenchroot
# (which runs it in the image's copy of the sources, with GIT_DIR and
# GIT_WORK_TREE pointing at the submodule's git dir for the revision dates).
#
# Zensical always builds into site/ under the project root and keeps a .cache/
# there: both need a writable checkout. OUT_DIR is replaced by the result.
set -eu

cd "$(dirname "$0")/.."
out=${1:-site}

# extensions/recipes.py is imported from the repo root
PYTHONPATH=. zensical build --strict --clean

if [ "$out" != site ]; then
    mkdir -p "$out"
    find "$out" -mindepth 1 -delete
    cp -R site/. "$out"/
fi
