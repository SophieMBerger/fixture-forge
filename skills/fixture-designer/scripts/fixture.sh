#!/usr/bin/env bash
# Wrapper used by the fixture-designer skill. Finds the repo this skill lives
# in (following symlinks) and runs the generator with the repo's virtualenv.
#
#   fixture.sh generate <params.json> <out.stl>   build, validate, write outputs
#   fixture.sh preview  <output-dir> [port]       serve the live viewer (run in background)
#   fixture.sh params                             list parameters, ranges, defaults
set -euo pipefail

src="${BASH_SOURCE[0]}"
while [ -L "$src" ]; do
  dir="$(cd -P "$(dirname "$src")" && pwd)"
  src="$(readlink "$src")"
  [[ "$src" != /* ]] && src="$dir/$src"
done
REPO="$(cd -P "$(dirname "$src")/../../.." && pwd)"

PY="$REPO/.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "fixture-designer: $REPO/.venv not found. Run $REPO/install.sh first." >&2
  exit 1
fi
export PYTHONPATH="$REPO${PYTHONPATH:+:$PYTHONPATH}"

cmd="${1:-}"; shift || true
case "$cmd" in
  generate)
    [ $# -eq 2 ] || { echo "usage: fixture.sh generate <params.json> <out.stl>" >&2; exit 64; }
    exec "$PY" -m fixture_gen --params "$1" --out "$2"
    ;;
  preview)
    [ $# -ge 1 ] || { echo "usage: fixture.sh preview <output-dir> [port]" >&2; exit 64; }
    exec "$PY" -m fixture_gen.preview --dir "$1" --port "${2:-8765}"
    ;;
  params)
    exec "$PY" -m fixture_gen --list-params
    ;;
  *)
    echo "usage: fixture.sh {generate|preview|params} ..." >&2; exit 64
    ;;
esac
