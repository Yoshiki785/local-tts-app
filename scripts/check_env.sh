#!/usr/bin/env bash
# Verify the environment for local-tts-app on macOS.
# - Required: python3 (>=3.11), say, sounddevice import, Ollama daemon
# - Optional: portaudio brew package, ffmpeg

set -u

ok()   { printf "  [ ok ] %s\n" "$*"; }
warn() { printf "  [warn] %s\n" "$*"; }
err()  { printf "  [FAIL] %s\n" "$*"; }

fail=0

echo "==> Python"
if command -v python3 >/dev/null 2>&1; then
  ver="$(python3 -c 'import sys;print("%d.%d"%sys.version_info[:2])' 2>/dev/null || echo "?")"
  case "$ver" in
    3.11|3.12|3.13|3.14|3.15)
      ok "python3 $ver"
      ;;
    *)
      err "python3 $ver — need >= 3.11"
      err "  fix: brew install python@3.11"
      fail=1
      ;;
  esac
else
  err "python3 not found"
  err "  fix: brew install python@3.11"
  fail=1
fi

echo "==> macOS \`say\` (TTS)"
if command -v say >/dev/null 2>&1; then
  if say -v '?' 2>/dev/null | grep -qi 'ja_JP\|kyoko\|otoya'; then
    ok "say is available with a Japanese voice"
  else
    warn "say is available but no Japanese voice detected"
    warn "  check: say -v '?' | grep -i japanese  (System Settings > Spoken Content to install)"
  fi
else
  err "say not found (this MVP targets macOS)"
  err "  fix: on Linux/RPi, swap app/tts.py to use espeak-ng or open_jtalk"
  fail=1
fi

echo "==> Ollama"
if command -v ollama >/dev/null 2>&1; then
  ok "ollama CLI present"
else
  err "ollama not found"
  err "  fix: brew install ollama  (or see https://ollama.com)"
  fail=1
fi
if curl -fsS http://localhost:11434/api/tags >/dev/null 2>&1; then
  ok "ollama daemon reachable at localhost:11434"
else
  err "ollama daemon not reachable"
  err "  fix: ollama serve   # in another terminal"
  fail=1
fi

echo "==> sounddevice / PortAudio"
if python3 -c "import sounddevice; sounddevice.query_devices()" >/dev/null 2>&1; then
  ok "sounddevice import + query_devices succeeded"
  if command -v brew >/dev/null 2>&1 && brew list --formula portaudio >/dev/null 2>&1; then
    ok "(also detected: brew portaudio installed)"
  fi
else
  err "could not import sounddevice or query devices"
  err "  fix 1 (preferred): pip install -r requirements.txt   # wheel often bundles PortAudio"
  err "  fix 2: brew install portaudio   # then reinstall sounddevice"
  fail=1
fi

echo "==> NumPy version (informational)"
np_ver="$(python3 -c 'import numpy; print(numpy.__version__)' 2>/dev/null || echo "")"
if [ -n "$np_ver" ]; then
  case "$np_ver" in
    2.*)
      warn "numpy $np_ver detected (2.x). faster-whisper may emit matmul RuntimeWarnings."
      warn "  fix: pip install --force-reinstall 'numpy>=1.26,<2'"
      ;;
    *)
      ok "numpy $np_ver"
      ;;
  esac
else
  warn "numpy not importable (install via: pip install -r requirements.txt)"
fi

echo "==> ffmpeg (optional)"
if command -v ffmpeg >/dev/null 2>&1; then
  ok "ffmpeg present (not required; faster-whisper bundles PyAV)"
else
  warn "ffmpeg not installed — that is fine; faster-whisper uses bundled PyAV"
fi

echo "==> logs/ writable"
if mkdir -p logs && [ -w logs ]; then
  ok "logs/ writable"
else
  err "cannot create or write logs/"
  fail=1
fi

echo
if [ "$fail" -eq 0 ]; then
  echo "All required checks passed."
  exit 0
else
  echo "Some required checks failed. See messages above."
  exit 1
fi
