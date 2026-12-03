#!/usr/bin/env bash
# One-command install: Python environment + Claude Code skill.
#   ./install.sh            install, and link the skill into ~/.claude/skills
#   ./install.sh --no-skill install the Python environment only
set -euo pipefail
cd "$(dirname "$0")"
REPO="$(pwd -P)"

if [ ! -x .venv/bin/python ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv --python 3.12 .venv
  else
    PY=""
    for c in python3.12 python3.11 python3.13 python3; do
      if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(not (3,11) <= sys.version_info[:2] <= (3,13))'; then
        PY="$c"; break
      fi
    done
    [ -n "$PY" ] || { echo "Need Python 3.11-3.13 (CadQuery wheels). Install one, or install uv." >&2; exit 1; }
    "$PY" -m venv .venv
  fi
fi

if command -v uv >/dev/null 2>&1; then
  uv pip install --python .venv/bin/python -r requirements.txt
else
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt
fi
.venv/bin/python -c "import cadquery; print('CadQuery', cadquery.__version__, 'OK')"

if [ "${1:-}" != "--no-skill" ]; then
  mkdir -p "$HOME/.claude/skills"
  ln -sfn "$REPO/skills/fixture-designer" "$HOME/.claude/skills/fixture-designer"
  echo "Skill linked: ~/.claude/skills/fixture-designer -> $REPO/skills/fixture-designer"
fi
echo "Done. Try: .venv/bin/python -m fixture_gen --params examples/rack-24.json --out output/rack.stl"
