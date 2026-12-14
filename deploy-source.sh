#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
mkdir -p .native/mycard
exec 9>.native/build.lock
flock -n 9 || { echo '已有构建进行中' >&2; exit 1; }
export DEPS_CACHE="$PWD/.native/cache"
if [[ -z ${DEPS_MODE:-} && -f .native/deps-mode ]]; then
    export DEPS_MODE="$(cat .native/deps-mode)"
fi
[[ ${KEEP_BUILD:-0} == [01] ]] || { echo 'KEEP_BUILD 只接受 0 或 1' >&2; exit 1; }
keep=${KEEP_RELEASES:-3}
[[ $keep =~ ^[1-9][0-9]{0,5}$ && $keep -ge 2 ]] || { echo 'KEEP_RELEASES 至少为 2' >&2; exit 1; }
release=$(mktemp -d "$PWD/.native/release-XXXXXXXX")
cleanup_failed_release() {
    if [[ ! .native/current -ef $release ]]; then rm -rf -- "$release"; fi
}
trap cleanup_failed_release EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
bash native/build.sh "$release/source" "$release"
if [[ ${CHECK_ONLY:-0} == 1 ]]; then exit 0; fi
if [[ ${KEEP_BUILD:-0} == 0 ]]; then rm -rf -- "$release/source"; fi
exec 8>.native/state.lock
flock 8
# An abrupt stop cannot run the service's EXIT trap. Reclaim its stale pointer
# only if no service or service startup holds the run lock.
(
    exec 7>.native/run.lock
    if flock -n 7 && [[ -L .native/running ]]; then
        rm -f -- .native/running
    fi
)
old=$(realpath -e .native/current 2>/dev/null || true)
ln -s ../mycard "$release/state"
ln -s "$release" "$release/next"
mv -Tf "$release/next" .native/current
trap - EXIT INT TERM
if ! python3 native/prune-releases.py .native "$keep" "$old"; then
    echo '新版本已发布，清理旧版本失败，请检查 .native 权限和磁盘。' >&2
fi
printf '构建已通过，版本目录 %s\n用 bash native/run.sh 启动。\n' "$release"
