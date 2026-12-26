#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
TARGET_DIR="${1:-$REPO_DIR}"
HITS=0

echo "Scanning $TARGET_DIR for secrets and embargoed identifiers..."

if [ -n "${SCAN_PYTHON_BIN:-}" ]; then
  PYTHON_BIN="$SCAN_PYTHON_BIN"
elif [ -x "$REPO_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$REPO_DIR/.venv/bin/python"
else
  PYTHON_BIN="$(command -v python3)"
fi

PATTERNS=$(PYTHONDONTWRITEBYTECODE=1 "$PYTHON_BIN" - <<'PY'
import os, typing

pats = set()
try:
    from sarvamai.types import text_to_speech_model as m
    union_args = typing.get_args(m.TextToSpeechModel)
    lits = [a for u in union_args for a in typing.get_args(u) if isinstance(a, str)]
    for lit in lits:
        if lit != "bulbul:v3":
            pats.add(lit)
            pats.add(lit.replace("_", "-"))
            pats.add(lit.replace("-", "_"))
            pats.add(lit.replace(":", "-"))
            pats.add(lit.replace(":", "_"))
except ImportError:
    # Graceful fallback for minimal CI or fresh clones without sarvamai installed
    pass

env_m = os.environ.get("SARVAM_TTS_MODEL", "").strip()
if env_m and env_m != "bulbul:v3":
    pats.add(env_m)
    pats.add(env_m.replace("_", "-"))
    pats.add(env_m.replace("-", "_"))
    pats.add(env_m.replace(":", "-"))
    pats.add(env_m.replace(":", "_"))

api_k = os.environ.get("SARVAM_API_KEY", "").strip()
if api_k and len(api_k) >= 8:
    pats.add(api_k)

for p in sorted(pats):
    if p:
        print(p)
PY
)

EXCLUDE_ARGS=(
  --exclude-dir=.venv
  --exclude-dir=node_modules
  --exclude-dir=.git
  --exclude-dir=__pycache__
  --exclude-dir=.pytest_cache
  --exclude-dir=intel
  --exclude-dir=expert-skills
)

while IFS= read -r pat; do
  [ -z "$pat" ] && continue
  if grep -rnI "${EXCLUDE_ARGS[@]}" -F "$pat" "$TARGET_DIR" >/dev/null 2>&1; then
    echo "FAIL: Found embargoed/secret pattern match in files:"
    grep -rlI "${EXCLUDE_ARGS[@]}" -F "$pat" "$TARGET_DIR"
    HITS=$((HITS + 1))
  fi
done <<< "$PATTERNS"

if grep -rnIE "${EXCLUDE_ARGS[@]}" "docs\.sarvam\.ai/[^[:space:]\"']*preview|preview\.sarvam\.ai|https?://[^[:space:]\"']*docs\.buildwithfern\.com" "$TARGET_DIR" >/dev/null 2>&1; then
  echo "FAIL: Found preview docs URL match:"
  grep -rlIE "${EXCLUDE_ARGS[@]}" "docs\.sarvam\.ai/[^[:space:]\"']*preview|preview\.sarvam\.ai|https?://[^[:space:]\"']*docs\.buildwithfern\.com" "$TARGET_DIR"
  HITS=$((HITS + 1))
fi

if grep -rnIE "${EXCLUDE_ARGS[@]}" "sk_[a-zA-Z0-9]{20,}" "$TARGET_DIR" >/dev/null 2>&1; then
  echo "FAIL: Found hardcoded API secret pattern match:"
  grep -rlIE "${EXCLUDE_ARGS[@]}" "sk_[a-zA-Z0-9]{20,}" "$TARGET_DIR"
  HITS=$((HITS + 1))
fi

if [ "$HITS" -eq 0 ]; then
  echo "PASS: Zero secret or embargoed identifier hits across $TARGET_DIR (including frontend/dist/ and data/)"
  exit 0
else
  echo "FAIL: $HITS embargo/secret violation group(s) detected."
  exit 1
fi
