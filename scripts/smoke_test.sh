#!/usr/bin/env bash
# Smoke test for local-tts-app.
# Bypasses the microphone and STT path; verifies LLM (and optionally TTS) end-to-end.

set -u

ok()   { printf "  [ ok ] %s\n" "$*"; }
err()  { printf "  [FAIL] %s\n" "$*"; }

cd "$(dirname "$0")/.." || exit 1

if [ -d ".venv" ] && [ -z "${VIRTUAL_ENV:-}" ]; then
  echo "Hint: source .venv/bin/activate before running this script."
fi

echo "==> Step 1: LLM-only round trip ('こんにちは', --no-tts, --once)"
if python3 main.py --text "こんにちは" --no-tts --once; then
  ok "LLM responded"
else
  rc=$?
  err "main.py --text exited with code $rc"
  err "  next: ollama serve  &&  ollama pull \"\$(grep -E '^\\s*model:' config.yaml | head -1 | awk '{print \$2}' | tr -d '\"')\""
  exit 1
fi

echo
echo "==> Step 2: TTS only (\`say\` with the Japanese voice from config)"
if command -v say >/dev/null 2>&1; then
  voice="$(grep -E '^\s*voice:' config.yaml | head -1 | awk '{print $2}' | tr -d '"')"
  voice="${voice:-Kyoko}"
  if say -v "$voice" "テストです" 2>/dev/null; then
    ok "say spoke with voice '$voice'"
  else
    err "say failed with voice '$voice'"
    err "  next: say -v '?' | grep -i japanese"
    exit 1
  fi
else
  err "say not found — this MVP targets macOS"
  err "  next: on Linux/RPi, swap app/tts.py to espeak-ng or open_jtalk"
  exit 1
fi

echo
echo "==> Step 3: integrated LLM + TTS (--text, --once)"
if python3 main.py --text "今日は何曜日ですか" --once; then
  ok "integrated LLM + TTS round trip succeeded"
else
  rc=$?
  err "main.py --text --once exited with code $rc"
  exit 1
fi

echo
echo "Smoke test passed."
echo "Microphone path is not exercised here. Run:  python3 main.py --once"
