#!/bin/sh
# One-line install of clickedu-mcp for macOS and Linux:
#   curl -LsSf https://raw.githubusercontent.com/elehmanndev/clickedu-mcp/main/install.sh | sh
# It installs uv if missing, installs clickedu-mcp as a tool (no git needed),
# runs the setup (school, login, pass file) and connects your AI apps.
# Run it again any time to update.
set -eu

SOURCE="${CLICKEDU_MCP_SOURCE:-https://github.com/elehmanndev/clickedu-mcp/archive/refs/heads/main.zip}"

say() { printf '\n==> %s\n' "$1"; }

if ! command -v uv >/dev/null 2>&1; then
  say "Installing uv (the Python runner clickedu-mcp needs)"
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
# uv's installer puts it in ~/.local/bin (or $XDG_BIN_HOME / $CARGO_HOME/bin).
PATH="$HOME/.local/bin:${XDG_BIN_HOME:-$HOME/.local/bin}:${CARGO_HOME:-$HOME/.cargo}/bin:$PATH"
export PATH
command -v uv >/dev/null 2>&1 || { echo "uv was not found after installing it. Open a new terminal and run this again."; exit 1; }

say "Installing clickedu-mcp"
uv tool install --force --reinstall --refresh-package clickedu-mcp --python 3.14 \
  "clickedu-mcp @ $SOURCE"
uv tool update-shell >/dev/null 2>&1 || true

BIN="$(uv tool dir --bin)/clickedu-mcp"
say "Setup"
# stdin is this script when piped from curl, so read the answers from the terminal.
if (exec </dev/tty) 2>/dev/null; then
  "$BIN" setup </dev/tty
else
  echo "No terminal to ask questions in. Run this next:  $BIN setup"
fi
