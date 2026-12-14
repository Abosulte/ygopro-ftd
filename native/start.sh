#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export PATH="$PWD/bin:$PATH"
umask 077
mkdir -p state/{config,logs,replays,decks}
cd srvpro
python3 configure.py
exec ../bin/node ygopro-server.js
