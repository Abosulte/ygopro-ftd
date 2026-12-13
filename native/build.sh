#!/usr/bin/env bash
# Shared by the Docker builder and deploy-source.sh. Both paths are new directories.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
work=$1
out=$2
app=$out/srvpro
mkdir -p "$work" "$out/bin" "$app/ygopro" "$app/windbot"
python3 "$root/native/upstream.py" --fetch "$work"

download() {
    curl -fsSL --retry 4 --retry-delay 3 "$1" -o "$work/$2"
    (cd "$work" && echo "$3  $2" | sha256sum -c -)
}
case $(uname -m) in
  x86_64) arch=x64; sum=4f2b175a6d53a5c617a80dba2676238a0688cef28c6da4eba35c7d844e66fcfb ;;
  aarch64) arch=arm64; sum=6e51a2ada00f0011cc266f65d98922b403d7ad88f809ca2aa615a5fe1ce6e86c ;;
  *) echo '需要 Linux x86_64 或 aarch64' >&2; exit 1 ;;
esac
download "https://nodejs.org/dist/v24.22.3/node-v24.22.3-linux-$arch.tar.xz" node.tar.xz "$sum"
tar -xJf "$work/node.tar.xz" -C "$work"
export PATH="$work/node-v24.22.3-linux-$arch/bin:$PATH"
cp "$(command -v node)" "$out/bin/"
download https://www.lua.org/ftp/lua-5.4.8.tar.gz lua.tgz 4f18ddae154e793e46eeab727c59ef1c0c0c2b744e7b94219710d76f530629ae
tar -xzf "$work/lua.tgz" -C "$work"
xz_version=5.8.5
download "https://github.com/tukaani-project/xz/releases/download/v$xz_version/xz-$xz_version.tar.gz" \
    xz.tgz 7393bd41ebac79c9817547f27b599a55db5574978f5902453f5a9e6665fec789
tar -xzf "$work/xz.tgz" -C "$work"
lzma_prefix="$work/lzma"
(
    cd "$work/xz-$xz_version"
    ./configure --prefix="$lzma_prefix" --libdir="$lzma_prefix/lib" \
        --enable-static --disable-shared --disable-nls --disable-xz --disable-xzdec \
        --disable-lzmadec --disable-lzmainfo --disable-scripts --disable-doc
    make -C src/liblzma -j "${JOBS:-4}"
    make -C src/liblzma install
)
test -s "$lzma_prefix/lib/liblzma.a"
cmake -S "$root" -B "$work/build" -DCMAKE_BUILD_TYPE=Release \
    -DYGOPRO="$work/ygopro" -DLUA="$work/lua-5.4.8" \
    -DLIBLZMA_LIBRARY="$lzma_prefix/lib/liblzma.a" -DLIBLZMA_INCLUDE_DIR="$lzma_prefix/include" \
    -DBUILD_TESTING="${BUILD_TESTING:-ON}"
cmake --build "$work/build" --parallel "${JOBS:-4}"
cp "$work/build/ygopro" "$app/ygopro/"
if [[ -x $work/build/check-core ]]; then
    cp "$work/build/check-core" "$app/ygopro/"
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
    echo "Node $(node -v), npm $(npm -v), Lua 5.4.8"
    sha256sum package-lock.json "$root/upstream.lock"
    npm ci --include=dev --ignore-scripts --no-fund --no-audit
    npm run build
    node --check ygopro-server.js
    node "$root/tests/stream.cjs" YGOProMessages.js
    node --test ./*.test.js
    # Keep upstream's production lock. Do not re-resolve the dependency tree.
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
