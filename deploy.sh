#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
mkdir -p .state
exec 9>.state/mycard-deploy.lock
flock -n 9 || { echo '已有部署进行中' >&2; exit 1; }
docker compose version >/dev/null
# Allow concurrent staging with the old srvpro2 project. Never read its .env.
envfile=.state/mycard.env
previous() {
    local value=''
    if [[ -f $envfile ]]; then value=$(sed -n "s/^$1=//p" "$envfile"); fi
    echo "${value:-$2}"
}
old_image_name=$(previous FTD_IMAGE ygopro-ftd-mycard:local)
GAME_PORT=${GAME_PORT:-$(previous GAME_PORT 4088)}
WS_PORT=${WS_PORT:-$(previous WS_PORT 7912)}
API_PORT=${API_PORT:-$(previous API_PORT 7922)}
API_HOST_BIND=${API_HOST_BIND:-${API_BIND:-$(previous API_HOST_BIND "$(previous API_BIND 127.0.0.1)")}}
WS_BIND=${WS_BIND:-$(previous WS_BIND 0.0.0.0)}
FTD_IMAGE=${FTD_IMAGE:-$(previous FTD_IMAGE ygopro-ftd-mycard:local)}
for port in "$GAME_PORT" "$WS_PORT" "$API_PORT"; do
    [[ $port =~ ^[1-9][0-9]{0,4}$ && $port -lt 65536 ]] || { echo "无效端口 $port" >&2; exit 1; }
done
[[ $WS_BIND =~ ^[0-9.]+$ && $API_HOST_BIND =~ ^[0-9.]+$ && $FTD_IMAGE =~ ^[a-zA-Z0-9._:/-]+$ ]] || exit 1
# An exported port or tag must not override the snapshot used to roll back.
compose_with() (
    local config=$1
    shift
    unset GAME_PORT WS_PORT WS_BIND API_PORT API_BIND API_HOST_BIND FTD_IMAGE
    docker compose --env-file "$config" "$@"
)
old_config=$envfile
if [[ ! -f $old_config ]]; then old_config=/dev/null; fi
old_container=$(compose_with "$old_config" ps -a -q srvpro)
old_image=''
old_running=false
if [[ -n $old_container ]]; then
    if [[ ! -f $envfile ]]; then
        echo "已有 srvpro 容器但缺少 $envfile。请先按原镜像和实际端口恢复环境文件，再部署。" >&2
        exit 1
    fi
    old_image=$(docker inspect --format '{{.Image}}' "$old_container")
    old_running=$(docker inspect --format '{{.State.Running}}' "$old_container")
fi

restore_container() {
    docker image tag "$old_image" "$old_image_name" || return
    if [[ $old_running == true ]]; then
        compose_with "$old_config" up -d --no-build --wait srvpro
    else
        compose_with "$old_config" up --no-start --no-build srvpro
    fi
}

switched=false
rollback() {
    local status=$?
    if [[ $status == 0 || ! -f $envfile.next ]]; then return; fi
    if [[ $switched == false ]]; then
        if [[ -n $old_image ]]; then docker image tag "$old_image" "$old_image_name" || return; fi
        rm -f -- "$envfile.next"
        return
    fi
    if [[ -n $old_image ]]; then
        if restore_container; then
            echo '部署失败，已恢复原容器配置与镜像。' >&2
            rm -f -- "$envfile.next"
            return
        fi
    elif compose_with "$envfile.next" rm --stop --force srvpro; then
        rm -f -- "$envfile.next"
        return
    fi
    echo "自动恢复失败，已保留 $envfile.next，另请检查服务和旧配置 $envfile。" >&2
}
trap rollback EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf '%s\n' "GAME_PORT=$GAME_PORT" "WS_PORT=$WS_PORT" "API_PORT=$API_PORT" \
    "API_HOST_BIND=$API_HOST_BIND" "WS_BIND=$WS_BIND" "FTD_IMAGE=$FTD_IMAGE" > "$envfile.next"
if [[ -n ${FTD_PREBUILT:-} ]]; then
    # Keep the deployment tag local so pull failures and rollbacks never change a registry tag.
    docker pull "$FTD_PREBUILT"
    docker image tag "$FTD_PREBUILT" "$FTD_IMAGE"
else
    compose_with "$envfile.next" build srvpro
fi
# No production volumes or host ports are attached to this disposable instance.
docker run --rm --init --entrypoint bash "$FTD_IMAGE" -eu -c '
    bash start.sh &
    pid=$!
    trap "kill $pid 2>/dev/null || true" EXIT
    for i in {1..60}; do
        kill -0 "$pid"
        if bin/node -e "fetch(\"http://127.0.0.1:7922/api/getrooms\").then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"; then
            VERIFY_STREAM=1 EXACT_ROOMS=1 bash check.sh
            exit
        fi
        sleep 1
    done
    exit 1
'
switched=true
compose_with "$envfile.next" up -d --no-build --wait --wait-timeout 150 srvpro
# Check a real child process before committing the deployment snapshot.
compose_with "$envfile.next" exec -T -w /opt/408/srvpro srvpro ../bin/node probe.cjs
mv -f "$envfile.next" "$envfile"
trap - EXIT INT TERM
cat "$envfile"
