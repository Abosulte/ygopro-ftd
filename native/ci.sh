#!/usr/bin/env bash
# Run inside a clean Debian/Ubuntu container, with a read-only repository at /src.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends git ca-certificates curl python3 xz-utils \
    util-linux build-essential cmake libsqlite3-dev libevent-dev mono-devel mono-xbuild
if [[ ${1:-} == system ]]; then
    apt-get install -y --no-install-recommends liblua5.4-dev liblzma-dev
elif [[ ${1:-} == system-lzma ]]; then
    apt-get install -y --no-install-recommends liblzma-dev
fi
useradd -m duel
mkdir /home/duel/ftd
tar -C /src --exclude=.git --exclude=.state --exclude=.native -cf - . | tar -C /home/duel/ftd -xf -
chown -R duel:duel /home/duel/ftd
runuser -u duel -- bash -s -- "${1:-}" <<'TEST'
set -euo pipefail
cd ~/ftd
case $1 in
    system) export DEPS_MODE=system ;;
    system-lzma) export DEPS_MODE=auto KEEP_BUILD=1 ;;
    *) export DEPS_MODE=bundled ;;
esac
CHECK_ONLY=1 bash deploy-source.sh
test ! -e .native/current
bash deploy-source.sh
release=$(realpath .native/current)
grep -Fx "mode=$DEPS_MODE" "$release/dependencies.txt"
for dep in node lua sqlite lzma event; do
    expected=$DEPS_MODE
    if [[ $1 == system-lzma ]]; then
        expected=bundled
        if [[ $dep == sqlite || $dep == event ]]; then expected=system; fi
    fi
    grep -F "$dep=$expected " "$release/dependencies.txt"
done
for program in ygopro check-core; do
    test -x "$release/srvpro/ygopro/$program"
    if [[ $1 != system ]] && readelf -d "$release/srvpro/ygopro/$program" | grep 'NEEDED.*liblzma'; then
        echo "$program unexpectedly links to a system liblzma" >&2
        exit 1
    fi
done
if [[ $1 == system-lzma ]]; then
    cmake -S . -B "$release/system-lzma" -DCMAKE_BUILD_TYPE=Release \
        -DYGOPRO="$release/source/ygopro" -DLUA="$release/source/lua-5.4.8"
    cmake --build "$release/system-lzma" --parallel 4
    test -x "$release/system-lzma/ygopro"
    test ! -e "$release/system-lzma/check-core"
    exit 0
fi
test ! -e "$release/source"
GAME_PORT=14088 API_PORT=17922 WS_PORT=17912 WINDBOT_PORT=12399 bash native/run.sh >server.log 2>&1 &
pid=$!
cleanup() {
    kill "$pid" 2>/dev/null || true
    wait "$pid" || true
    tail -n 60 server.log
}
trap cleanup EXIT
curl -fsS --retry 30 --retry-connrefused --retry-delay 1 -o /dev/null http://127.0.0.1:17922/api/getrooms
EXACT_ROOMS=1 bash native/verify.sh
TEST
