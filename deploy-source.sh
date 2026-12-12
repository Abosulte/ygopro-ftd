#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
mkdir -p .native/mycard
exec 9>.native/build.lock
flock -n 9 || { echo '已有构建进行中' >&2; exit 1; }
release=$(mktemp -d "$PWD/.native/release-XXXXXXXX")
bash native/build.sh "$release/source" "$release"
ln -s ../mycard "$release/state"
ln -s "$release" "$release/next"
mv -Tf "$release/next" .native/current
printf '构建已通过，版本目录 %s\n用 bash native/run.sh 启动。\n' "$release"
