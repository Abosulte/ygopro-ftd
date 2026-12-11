#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
root=$PWD
[[ $EUID != 0 ]] || { echo "请以运行游戏服的普通账户构建" >&2; exit 1; }
umask 077
mkdir -p .native
exec 9>.native/build.lock
flock -n 9 || { echo "正在构建源码版本" >&2; exit 1; }
source upstream.lock
build=$(mktemp -d "$root/.native/release-XXXXXXXX")
source prepare.sh

case $(uname -m) in
  x86_64) arch=x64; sum=8cca2e7a67e8e7d21ba7929638b18c5ad1c77a3229c1105b687dd1522b7c3fc6 ;;
  aarch64) arch=arm64; sum=9e5b85bcf94d014fa1790a3215f9d72974ad5832fa9f9b9459fa01d415fd30af ;;
  *) echo "需要 Linux x86_64 或 aarch64" >&2; exit 1 ;;
esac
curl -fLSs --retry 3 "https://nodejs.org/dist/v26.15.0/node-v26.15.0-linux-$arch.tar.xz" -o "$build/node.tar.xz"
echo "$sum  $build/node.tar.xz" | sha256sum -c -
mkdir "$build/node"
tar -xJf "$build/node.tar.xz" --strip-components=1 -C "$build/node"
# Ubuntu 24.04 ships an older compiler than the Angelus build uses.
source /etc/os-release
if [[ $ID == ubuntu && $VERSION_ID == 24.04 ]]; then
  checkout https://github.com/emscripten-core/emsdk.git 3.1.69 "$build/emsdk"
  "$build/emsdk/emsdk" install 3.1.69
  "$build/emsdk/emsdk" activate 3.1.69
  source "$build/emsdk/emsdk_env.sh"
fi
export PATH="$build/node/bin:$PATH"
checkout https://github.com/premake/premake-core.git v5.0.0 "$build/premake"
(cd "$build/premake" && ./Bootstrap.sh)
checkout https://code.moenext.com/nanahira/ygopro-core.git "$CORE" "$build/core"
git -C "$build/core" apply "$root/patches/core.patch"
(
  cd "$build/core"
  curl -fLSs --retry 3 https://www.lua.org/ftp/lua-5.4.9.tar.gz -o lua.tgz
  echo '2335b6c582a52654f94612bf10d2f4672805d05329aa6568b1d8cd9e5c6fb8e6  lua.tgz' | sha256sum -c -
  tar -xzf lua.tgz
  mv lua-5.4.9 lua
  cp premake/lua.lua lua/premake5.lua
  ln -s premake/dll.lua dll.lua
  "$build/premake/bin/release/premake5" gmake --file=dll.lua --os=emscripten
  make -C build config=release_wasm_esm -j"${JOBS:-4}"
)
resources="$build/ygopro"
mkdir "$resources"
checkout https://code.moenext.com/nanahira/ygopro-scripts.git "$SCRIPT" "$resources/script"
cp "$build/cards/408.cdb" "$resources/cards.cdb"
cp "$build/cards/lflist.conf" "$resources/lflist.conf"
# A real directory keeps the upstream resource walker independent of symlink traversal.
mv "$build/expansions" "$resources/expansions"
(cd "$build/angelus" && node ci/install-deps.mjs && npm run build)
(cd "$build/srvpro2" && npm ci && npm run build)
checkout https://code.moenext.com/nanahira/windbot.git "$WINDBOT" "$build/windbot-src"
(
  cd "$build/windbot-src"
  # The container uses a private network. Bind the native service to loopback.
  test "$(grep -Fc 'new TcpListener(IPAddress.Any, serverPort)' ServerModeHost.cs)" -eq 1
  sed -i 's/new TcpListener(IPAddress.Any, serverPort)/new TcpListener(IPAddress.Loopback, serverPort)/' ServerModeHost.cs
  xbuild WindBot.sln /p:Configuration=Release /p:TargetFrameworkVersion=v4.8 /p:OutDir="$build/windbot/"
)
cp "$build/cards/408.cdb" "$build/windbot/cards.cdb"
mkdir -p .native/data
ln -s "$root/.native/data" "$build/srvpro2/data"
test -s "$build/core/build/bin/wasm_esm/Release/libocgcore.wasm"
test -s "$build/windbot/WindBot.exe"
test -s "$build/angelus/dist/main.js"
test -s "$build/srvpro2/dist/index.js"
ln -s "$build" "$build/next"
mv -Tf "$build/next" .native/current
ln -s ".native/current/ygopro/expansions" "$build/link"
mv -Tf "$build/link" expansions
printf '源码版本已构建到 %s\n运行 bash native/run.sh 或重启 ygopro-ftd 用户服务。\n' "$build"
