#!/usr/bin/env bash
# Shared by the Docker builder and deploy-source.sh. Both paths are new directories.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
work=$1
out=$2
app=$out/srvpro
mkdir -p "$work" "$out/bin" "$app/ygopro" "$app/windbot"
DEPS_MODE=${DEPS_MODE:-auto}
DEPS_CACHE=${DEPS_CACHE:-$work/cache}
NEED_LZMA_EXT=1
if [[ ${BUILD_TESTING:-ON} == OFF ]]; then NEED_LZMA_EXT=0; fi
source "$root/native/deps.sh"
for tool in curl git python3 tar gcc g++ make cmake xbuild mono; do
    command -v "$tool" >/dev/null || { echo "缺少基础工具 $tool" >&2; exit 1; }
done
plan_dependencies
if [[ ${origin[node]} == bundled ]]; then
    command -v xz >/dev/null || { echo '请安装 xz-utils 以解包 Node' >&2; exit 1; }
fi
if [[ ${CHECK_ONLY:-0} == 1 ]]; then
    report
    echo '依赖预检完成，未构建或切换版本。'
    exit 0
fi
mkdir "$work/node"
install_node "$work/node"
activate_node "$work/node"
cp "$work/node/bin/node" "$out/bin/"
{ report; echo 'runtime=bin/node'; } | tee "$out/dependencies.txt"
python3 "$root/native/upstream.py" --fetch "$work"
git -C "$work/srvpro" apply "$root/native/srvpro-deps.patch"

source "$root/native/engine.sh"
build_engine "$root" "$work" "$work/ygopro" "$app/ygopro" -DBUILD_TESTING="${BUILD_TESTING:-ON}"
if [[ $NEED_LZMA_EXT == 1 ]]; then test -x "$work/build/check-core"; fi
if [[ -x $work/build/check-core ]]; then
    cp "$work/build/check-core" "$app/ygopro/"
    snapshot_libraries "$app/ygopro/check-core"
fi
(
    cd "$work/windbot"
    xbuild WindBot.csproj /p:Configuration=Release /p:TargetFrameworkVersion=v4.8 /p:OutDir="$app/windbot/"
    test -s "$app/windbot/WindBot.exe"
)
python3 "$root/native/resources.py" "$work" "$app"
cp "$root/expansions/script/special.lua" "$app/ygopro/expansions/script/"
if [[ -x $app/ygopro/check-core ]]; then
    (cd "$app/ygopro" && ./check-core)
fi
(
    cd "$work/srvpro"
    sha256sum package-lock.json "$root/upstream.lock"
    npm ci --include=dev --ignore-scripts --no-fund --no-audit
    npm run build
    node --check ygopro-server.js
    node "$root/tests/stream.cjs" YGOProMessages.js
    # The optional Rust helper is not shipped with this server.
    (
        if [[ -z ${SPAWN_HELPER_BIN:-} && ! -x spawn-helper/target/release/spawn-helper ]]; then
            GLOBIGNORE='./spawn-helper.test.js:./spawn-room.test.js'
        fi
        node --test ./*.test.js
    )
    # Use the same patched lock for build and production. Never re-resolve at deployment.
    cp package.json package-lock.json "$app/"
    cp ./*.js "$app/"
    cp -a data data-manager msg-polyfill "$app/"
    cd "$app"
    npm ci --omit=dev --ignore-scripts --no-fund --no-audit
)
cp "$root/config/default.json" "$app/408.json"
cp "$root/native/configure.py" "$root/native/replay-retention.cjs" "$root/tests/rooms.cjs" "$root/native/probe.cjs" "$app/"
cp "$root/native/start.sh" "$root/native/check.sh" "$root/upstream.lock" "$out/"
for dir in config logs replays decks; do
    ln -s "../state/$dir" "$app/$dir"
done
mkdir -p "$app/plugins"
printf 'Built %s\n' "$out"
