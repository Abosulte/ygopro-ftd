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
GAME_PORT=${GAME_PORT:-$(previous GAME_PORT 4088)}
WS_PORT=${WS_PORT:-$(previous WS_PORT 7912)}
API_PORT=${API_PORT:-$(previous API_PORT 7922)}
API_BIND=${API_BIND:-$(previous API_BIND 127.0.0.1)}
FTD_IMAGE=${FTD_IMAGE:-$(previous FTD_IMAGE ygopro-ftd-mycard:local)}
for port in "$GAME_PORT" "$WS_PORT" "$API_PORT"; do
    [[ $port =~ ^[1-9][0-9]{0,4}$ && $port -lt 65536 ]] || { echo "无效端口 $port" >&2; exit 1; }
done
[[ $API_BIND =~ ^[0-9.]+$ && $FTD_IMAGE =~ ^[a-zA-Z0-9._:/-]+$ ]] || exit 1
printf '%s\n' "GAME_PORT=$GAME_PORT" "WS_PORT=$WS_PORT" "API_PORT=$API_PORT" \
    "API_BIND=$API_BIND" "FTD_IMAGE=$FTD_IMAGE" > "$envfile.next"
docker compose --env-file "$envfile.next" build srvpro
docker compose --env-file "$envfile.next" up -d --no-build --wait srvpro
mv -f "$envfile.next" "$envfile"
cat "$envfile"
