# Shared by the Compose and native builds. Caller sets build and loads upstream.lock.
checkout() {
    local url=$1 ref=$2 dir=$3
    shift 3
    git init -q "$dir"
    git -C "$dir" remote add origin "$url"
    if (( $# )); then
        git -C "$dir" sparse-checkout set --no-cone "$@"
        git -C "$dir" fetch --filter=blob:none --depth 1 origin "$ref"
    else
        git -C "$dir" fetch --depth 1 origin "$ref"
    fi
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
