#!/usr/bin/env bash
# Install or update the Telegram module into ~/.claude on this Mac.
#
#   modules/telegram/install.sh               files, Python venv and speech models
#   modules/telegram/install.sh --files-only  files only (updates after a git pull, tests)
#
# Safe to run again. It never writes ~/.claude/telegram.env or ~/.claude/settings.json,
# and never loads the LaunchAgent: it prints those steps instead.
set -euo pipefail

SRC="$(cd "$(dirname "$0")/files" && pwd)"
TB="$HOME/.claude/total-build"
FILES_ONLY=0
[ "${1:-}" = "--files-only" ] && FILES_ONLY=1

mkdir -p "$TB"/{models,runs,codes,inbox} "$HOME/.claude/hooks" "$HOME/.claude/commands"
cp "$SRC"/total-build/*.py "$TB/"
cp "$SRC/hooks/total-build-notify.py" "$HOME/.claude/hooks/"
cp "$SRC/commands/telegram.md" "$HOME/.claude/commands/"
# The poller runs voice.py directly, and voice.py needs the venv's soundfile and kokoro.
sed -i '' "1s|.*|#!$TB/venv/bin/python|" "$TB/voice.py"
chmod +x "$TB"/*.py "$HOME/.claude/hooks/total-build-notify.py"
echo "files: copied to $TB"

if [ "$FILES_ONLY" = 0 ]; then
  for bin in ffmpeg whisper-cli uv; do
    command -v "$bin" >/dev/null || { echo "missing $bin: brew install ffmpeg whisper-cpp uv" >&2; exit 1; }
  done
  if [ ! -x "$TB/venv/bin/python" ]; then
    # Python 3.12: onnxruntime has no wheels for the newest Pythons.
    uv venv --python 3.12 "$TB/venv"
  fi
  uv pip install --python "$TB/venv/bin/python" -q kokoro-onnx==0.5.0 soundfile==0.14.0 markdown==3.10.3
  fetch() {  # url, file
    [ -s "$TB/models/$2" ] && return
    echo "downloading $2"
    curl -fL --progress-bar -o "$TB/models/$2.part" "$1" && mv "$TB/models/$2.part" "$TB/models/$2"
  }
  fetch https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin ggml-large-v3-turbo.bin
  fetch https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx kokoro-v1.0.onnx
  fetch https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin voices-v1.0.bin
  [ -x "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ] || echo "note: Google Chrome not found; voice.py sendmd (PDFs) will fail"
fi

LABEL="com.$(id -un).telegram-inbox"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
if [ ! -f "$PLIST" ]; then
  mkdir -p "$(dirname "$PLIST")"
  sed -e "s|__HOME__|$HOME|g" -e "s|__USER__|$(id -un)|g" "$SRC/launchd/telegram-inbox.plist.template" > "$PLIST"
  echo "launchd: wrote $PLIST (not loaded)"
fi

echo
echo "Manual steps still open on this Mac:"
[ -f "$HOME/.claude/telegram.env" ] || echo "  - create ~/.claude/telegram.env (chmod 600) with this Mac's own bot token and chat id (TELEGRAM.md step 1)"
grep -q total-build-notify "$HOME/.claude/settings.json" 2>/dev/null || echo "  - merge the Stop and PostToolUse hooks into ~/.claude/settings.json (TELEGRAM.md step 4)"
if launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1; then
  echo "  - restart the poller so it runs the new code: launchctl kickstart -k gui/$(id -u)/$LABEL"
else
  echo "  - start the poller: launchctl load $PLIST"
fi
