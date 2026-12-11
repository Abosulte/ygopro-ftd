# Shared by the Compose and native builds. Caller sets build and loads upstream.lock.
checkout() {
    local url=$1 ref=$2 dir=$3
    shift 3
    git init -q "$dir"
    git -C "$dir" remote add origin "$url"
    local fetch_args=(--depth 1)
    if (( $# )); then
        git -C "$dir" sparse-checkout set --no-cone "$@"
        fetch_args+=(--filter=blob:none)
    fi
    local attempt
    for attempt in 1 2 3; do
        if git -C "$dir" fetch "${fetch_args[@]}" origin "$ref"; then
            break
        fi
        if (( attempt == 3 )); then return 1; fi
        sleep "$((attempt * 3))"
    done
    git -C "$dir" checkout -q --detach FETCH_HEAD
}
checkout https://code.moenext.com/nanahira/srvpro2.git "$SRVPRO" "$build/srvpro2"
checkout https://code.moenext.com/nanahira/ygoangelus.git "$ANGELUS" "$build/angelus"
checkout https://github.com/Abosulte/ygopro-scripts "$CARDS" "$build/cards" /408.cdb /lflist.conf
checkout https://github.com/MasterYuten/ygo_TTT-MIX main "$build/ttt" /TTT-MIX/script/ /TTT-MIX/lflist.conf
mkdir "$build/expansions"
cp -r "$build/ttt/TTT-MIX/script" "$build/ttt/TTT-MIX/lflist.conf" "$build/expansions/"
test -s "$build/expansions/lflist.conf"
test -n "$(find "$build/expansions/script" -name '*.lua' -print -quit)"
git -C "$build/srvpro2" apply "$PWD/patches/srvpro2.patch"
git -C "$build/angelus" apply "$PWD/patches/angelus.patch"
cp patches/core.patch "$build/angelus/"
