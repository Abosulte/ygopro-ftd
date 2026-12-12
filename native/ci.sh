#!/usr/bin/env bash
# Run inside a clean Debian/Ubuntu container, with a read-only repository at /src.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends git ca-certificates curl python3 xz-utils \
    util-linux build-essential cmake libsqlite3-dev libevent-dev liblzma-dev mono-devel mono-xbuild
useradd -m duel
mkdir /home/duel/ftd
tar -C /src --exclude=.git --exclude=.state --exclude=.native -cf - . | tar -C /home/duel/ftd -xf -
chown -R duel:duel /home/duel/ftd
runuser -u duel -- bash <<'TEST'
set -euo pipefail
cd ~/ftd
bash deploy-source.sh
GAME_PORT=14088 API_PORT=17922 WS_PORT=17912 WINDBOT_PORT=12399 bash native/run.sh >server.log 2>&1 &
pid=$!
cleanup() {
    kill "$pid" 2>/dev/null || true
    wait "$pid" || true
    tail -n 60 server.log
}
trap cleanup EXIT
curl -sS --retry 30 --retry-connrefused --retry-delay 1 -o /dev/null http://127.0.0.1:17922/
EXACT_ROOMS=1 bash native/verify.sh
TEST
