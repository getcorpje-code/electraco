#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
# Explicit opt-in for the authenticated ChatGPT preview container only.
export ELECTRA_FRAME_ANCESTORS="${ELECTRA_FRAME_ANCESTORS:-'self' https://chatgpt.com https://*.chatgpt.com https://chatgpt.site https://*.chatgpt.site}"
export ELECTRA_COOKIE_SAMESITE=none
export ELECTRA_SECURE_COOKIE=1
export ELECTRA_PARTITIONED_COOKIE=1
exec python server.py --port "${PORT:-3000}"
