# FTD 合服部署与维护

[返回首页](../README.md) · [依赖模式](#原生依赖模式) · [监听与端口](#监听与端口) · [systemd](#systemd-用户服务) · [验证与管理](#验证与管理) · [原生升级](#linux-原生) · [Docker 升级](#docker)

首次安装见 [Docker 一键部署](../README.md#docker-一键部署) 或 [Linux 原生源码部署](../README.md#linux-原生源码部署)。本文命令从 Git 仓库根目录执行，默认进程为 `srvpro`。同机保留的旧 srvpro2 服务应使用独立的目录、配置和数据卷。

## 原生依赖模式

原生版默认 `DEPS_MODE=auto`。先按下表检查，失败的组件单独使用自带版本。`system` 模式下任何一项检查失败都会停止，`bundled` 跳过系统组件探测。Docker 构建固定使用 `bundled`，不会根据宿主机的 PATH 改变。

| 组件 | 系统环境通过条件 | 自带版本 |
| --- | --- | --- |
| Node.js 和 npm | Node 22 或 24，npm 9 以上，npm 报告的 Node 版本一致。两者作为一组选择 | Node 24.24.0 与配套 npm 11.21.3 |
| Lua | Lua 5.4 头文件和 C++ 库，可以创建并关闭 Lua 状态 | 5.4.8，按 C++ 编译 |
| liblzma | 按录像格式实际压缩、解压并核对内容，默认要求 `LZMA1EXT` 以构建 `check-core` | XZ 5.8.5 |
| SQLite | 可编译并打开内存数据库 | 3.55.0 |
| libevent | 可启用 pthreads 并创建事件循环 | 2.1.13 |

CMake 3.20+、C/C++ 工具链、Python、Git、解包工具和 Mono 仍由系统提供。只想使用系统库时，在[基础安装清单](../README.md#linux-原生源码部署)之外准备配套 Node 与 npm，在 Debian 或 Ubuntu 安装 `liblua5.4-dev liblzma-dev libsqlite3-dev libevent-dev`。Ubuntu 22.04 的旧版 liblzma 可能缺少录像工具所需的接口，建议使用 `auto` 或 `bundled`。

### 固定生产配置

在原仓库根目录执行下列命令。后续升级保持该文件即可。显式传入的 `DEPS_MODE` 优先，改回自动检测可将文件内容设为 `auto`。

```bash
mkdir -p .native
printf '%s\n' bundled > .native/deps-mode
CHECK_ONLY=1 bash deploy-source.sh
```

预检不会下载组件、发布新版本或重启服务。确认配置后按[首次安装](../README.md#linux-原生源码部署)或[升级步骤](#linux-原生)构建。依赖模式在构建阶段生效，systemd 启动时无需指定。

### 核对版本和缓存

`.native/current/dependencies.txt` 记录最新发布版本的选择结果，`.native/running/dependencies.txt` 对应当前进程。两者在构建后、重启前可以不同。脚本将选定的 Node 复制到发布目录的 `bin/node`，启动与验收直接使用它。自带引擎库静态链接，所选的系统引擎动态库复制至 `srvpro/ygopro/.libs/` 并验证加载路径。系统升级后要重新构建并切换，运行实例才会使用新版本。

[检测脚本](../native/deps.sh)按 SHA-256 缓存上游归档到 `.native/cache/`。命中后仍校验内容，损坏时重新下载。源码和 npm 包仍按各自版本锁获取，完整部署需要联网。系统工具及基础运行库继续由发行版管理。

## 监听与端口

| 服务 | 默认端口 | Docker 宿主机 | Linux 原生 |
| --- | --- | --- | --- |
| 游戏 TCP | `GAME_PORT=4088` | 所有地址 | `GAME_BIND`，默认 `::` |
| Neos WebSocket | `WS_PORT=7912` | `WS_BIND=0.0.0.0` | `NEOS_BIND`，默认跟随 `GAME_BIND` |
| 管理 HTTP | `API_PORT=7922` | `API_HOST_BIND=127.0.0.1`，兼容 `API_BIND` | `API_BIND=127.0.0.1` |
| 管理 HTTPS | 默认关闭，预设 7923 | 默认不发布 | `HTTPS_PORT`，共用 `API_BIND` |
| 本地 WindBot | `WINDBOT_PORT=2399` | 仅容器内回环 | 仅本机回环 |

如只通过同机反代使用 Neos，可将对应监听地址设为 `127.0.0.1`。同机运行其他服务时，为所有启用的监听选择空闲端口。原生版关闭 Neos、HTTPS 或本地 WindBot 后不再预留相应端口。构建并行度通过 `JOBS` 设置，默认 4。

### Docker 配置

容器内游戏、Neos 和 HTTP 监听 `0.0.0.0`。默认 Compose 项目名为 `ygopro-ftd-mycard`，使用一个 `state` 命名卷。`deploy.sh` 读取显式环境变量和 `.state/mycard.env`，忽略工作目录的 `.env`。部署成功后保留端口和镜像设置。手动运行 Compose 时也请指定这个文件。

```bash
GAME_PORT=14088 WS_PORT=17912 API_PORT=17922 JOBS=2 bash deploy.sh
bash verify.sh
docker compose --env-file .state/mycard.env ps
docker compose --env-file .state/mycard.env logs --tail 100 srvpro
```

默认 `bash deploy.sh` 在本机构建。Linux amd64 也可以设置 `FTD_PREBUILT=ghcr.io/abosulte/ygopro-ftd:main` 拉取镜像，生产建议将 `main` 换成通过验收的完整提交 SHA。若镜像未公开，需先用有包读取权限的账号登录 GHCR。拉取失败时停止部署。

`FTD_PREBUILT` 只控制当次镜像来源。拉取后使用本地标签 `FTD_IMAGE`（默认 `ygopro-ftd-mycard:local`），沿用相同的试跑、切换与失败回退。下一次升级若仍需拉取，请再次指定 `FTD_PREBUILT`。容器健康检查留出 30 秒启动宽限期，部署最多等待 150 秒。Docker 日志按 10 MB 轮转，最多 3 个文件。卷内应用日志另行管理。

换端口会重新部署当前项目。要与旧服同时试跑，需保证项目、数据卷和监听完全独立。旧服结束并释放端口后，再用 `GAME_PORT=4088 WS_PORT=7912 API_PORT=7922 bash deploy.sh` 切回。

脚本先用独立容器验收房间、录像和代理连接。正式切换后检查 HTTP 房间列表、游戏 TCP、其他启用的监听和真实入房，成功后才更新 `.state/mycard.env`。单独运行 `verify.sh` 不触发回退。

- 切换失败会尝试恢复原容器的镜像和端口。自动恢复失败时保留 `.state/mycard.env.next`。卷内写入需从备份恢复。
- 如果已有容器但缺少 `.state/mycard.env`，部署会在构建前停止。用 `docker compose --env-file /dev/null ps -a` 和 `docker inspect <容器 ID>` 核对镜像与端口，再恢复该文件。

### 原生配置

环境变量在每次启动时生效。示例使用一组替代端口，需在启动前停掉当前目录的旧进程。

```bash
GAME_PORT=14088 WS_PORT=17912 API_PORT=17922 WINDBOT_PORT=12399 bash native/run.sh
```

### systemd 用户服务

以下示例使用 `~/ygopro-ftd`。先停止前台实例。需要固定端口时，在 `[Service]` 中添加如 `Environment=GAME_PORT=14088` 的设置。

```bash
mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/ygopro-ftd-mycard.service <<'UNIT'
[Unit]
Description=YGOPro mycard FTD
After=network.target

[Service]
WorkingDirectory=%h/ygopro-ftd
ExecStart=/bin/bash %h/ygopro-ftd/native/run.sh
Restart=on-failure
RestartSec=5
KillMode=control-group
UMask=0077

[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now ygopro-ftd-mycard
sudo loginctl enable-linger "$(id -un)"
journalctl --user -u ygopro-ftd-mycard -f
```

`journalctl -f` 会持续显示日志，按 Ctrl+C 退出查看。若主机未保留用户日志，使用 `systemctl --user status ygopro-ftd-mycard` 和 `.native/mycard/logs/` 排查。

## 验证与管理

| 操作 | Docker | 原生 |
| --- | --- | --- |
| 对局与回放验收 | `bash verify.sh` | `bash native/verify.sh` |
| 额外检查全量卡片脚本 | `AUDIT_CARDS=1 bash verify.sh` | `AUDIT_CARDS=1 bash native/verify.sh` |
| 使用固定示例房名 | `EXACT_ROOMS=1 bash verify.sh` | `EXACT_ROOMS=1 bash native/verify.sh` |

默认验收会创建真实房间，使用随机后缀并留下测试录像。固定房名只用于隔离环境。脚本按默认房规、禁限表、管理员账户和录像设置检查。生产实例若已定制这些内容，可在独立的默认配置实例上回归。

1. 检查端口、管理接口、并发建房、五张起手、首回合抽牌、比赛第二局、双打、观战和 WindBot 准备。
2. 普通与 FTD 房均测试断线重连，以相同身份、密码和卡组恢复手牌及待操作消息。默认窗口 180 秒。普通直连依赖原 IP 和玩家名，代理及认证沿用上游逻辑。
3. 确认默认表拒绝冰霜腕龙、第三表允许该卡，区分禁限表拒绝与卡库缺卡。逐字节对比客户端和服务端 YRP，重放种子、卡组和操作。用 `DR35` 抽空牌库，核对录像胜方与胜因。
4. 按[客户端指南](clients.md)安装资源，实际播放 FTD 录像。默认双方起手 5 张，先攻第一个抽卡阶段后变为 6 张。核对后续操作和结局。

双打观战回归使用普通 `T#` 房（隔离环境固定为 `T#1111`）。第五人第二回合加入。直连测试让一方两人投票投降，代理测试使用同一回环出口，走上游本地队友免确认分支。两者都要求观战者按顺序收到胜负、与玩家一致的录像和对局结束。图形客户端需另验保存窗口，测试时关闭自动保存。

默认构建包含 `check-core` 并检查全量卡片脚本。开发时 `BUILD_TESTING=OFF` 可跳过工具，完整验收需重新启用。直接配置 CMake 时也会做编解码往返测试。缺少 `LZMA1EXT` 时跳过工具，仍可编译服务器。无模拟器的交叉编译只检查编译和链接。[样例与覆盖范围](validation.md) · [集成工作流](https://github.com/Abosulte/ygopro-ftd/actions/workflows/integration.yml)

### 配置与存档

| 内容 | Docker 容器内 | 原生仓库内 |
| --- | --- | --- |
| 配置与管理账户 | `/opt/408/state/config/` | `.native/mycard/config/` |
| 服务端 YRP | `/opt/408/state/replays/` | `.native/mycard/replays/` |
| 日志、赛事卡组 | `/opt/408/state/{logs,decks}/` | `.native/mycard/{logs,decks}/` |
| 对局资源 | `/opt/408/srvpro/ygopro/` | `.native/running/srvpro/ygopro/` |

首次启动从 [default.json](../config/default.json) 生成配置，随机生成 `admin` 密码。在可信终端按部署方式选择一条命令查看。

```bash
# Docker
docker compose --env-file .state/mycard.env exec srvpro cat state/config/admin_user.json
# 原生
cat .native/mycard/config/admin_user.json
```

修改 `config.json` 前先停服备份。启动时会补齐缺失的默认键，保留已有值，监听参数由启动脚本管理。需采用新默认值时可删除对应键再重启。模板缺失时已有实例可沿用原配置，但不会补齐新字段。

管理接口沿用 srvpro 的 `/api/getrooms`、`/api/message` 等路径。认证参数 `username` 和 `pass` 出现在查询串中，请使用本机、SSH 隧道或受保护的反代访问，避免在日志中记录敏感参数。旧 srvpro2 的认证和牌局历史需要另行迁移。

### 录像保留

独立录像保存在 `replays/`。启动时及每小时检查本版生成的 `ftd-local-*.yrp`，默认保留最近 30 天，最多 5000 份。`modules.local_replay_retention.max_days` 和 `max_files` 可分别设为 0，停用相应限制。

其他旧录像、诊断录像、赛事与数据库录像由管理员单独保存。比赛结束后仍向玩家发送各局录像。云录像、对局日志检索和赛事后台需按 [srvpro](https://github.com/mycard/srvpro) 另配 MySQL、相应模块及管理员权限。

### 远程 WindBot

内置 WindBot 监听回环地址。使用独立 WindBot 时，向机器人传入 `ServerAddress=<私网地址>`（使用旧版 `windbot.patch` 时为 `ServerBind=<私网地址>`）、`ServerPort=<端口>`，设置 srvpro 的 `modules.windbot.spawn=false`、`server_ip`、`port` 及机器人可达的 `my_ip`。远程端口由 `modules.windbot.port` 管理。请通过私网和防火墙限制访问。

## 升级和回退

**先等对局结束，再停服备份。** 重启会中断剩余对局。切换程序版本后仍复用原有状态。若配置或数据库结构发生变化，请在停服状态下另行恢复相应备份。

### Linux 原生

以下命令使用前文的 systemd 用户服务。前台运行时也可先构建，等对局结束后在原终端停服，备份数据，再用 `bash native/run.sh` 启动。

**第一步，保留旧版本并构建。** 在原目录用原部署账号执行。构建成功才切换 `.native/current`，正在运行的进程继续使用 `.native/running` 指向的版本。

```bash
cd ~/ygopro-ftd &&
  git pull --ff-only &&
  previous=$(realpath -e .native/running || realpath -e .native/current) &&
  echo "$previous" > .native/previous &&
  bash deploy-source.sh
```

**第二步，停服、备份并切换。** 复用 `.native/mycard/` 和已有的 `modules.trusted_proxies`。备份失败时服务会保持停止状态。

```bash
umask 077
systemctl --user stop ygopro-ftd-mycard &&
  cp -a .native/mycard ".native/backup-$(date +%Y%m%d-%H%M%S)" &&
  systemctl --user start ygopro-ftd-mycard &&
  systemctl --user status ygopro-ftd-mycard --no-pager
```

**第三步，等待就绪并验收。** 确认运行目录指向本次构建后再测试。

```bash
test .native/running -ef .native/current && bash native/verify.sh
```

**需要回退时**，确认 `.native/previous` 记录的目录仍在，切回旧版本，待服务就绪后重新验收。

```bash
previous=$(cat .native/previous)
test -d "$previous" &&
  systemctl --user stop ygopro-ftd-mycard &&
  ln -s "$previous" .native/rollback &&
  mv -Tf .native/rollback .native/current &&
  systemctl --user start ygopro-ftd-mycard
```

<details>
<summary>版本清理与异常停服</summary>

原生发布默认在切换前清理当次 `source/` 中的源码和编译中间文件。需调试时用 `KEEP_BUILD=1 bash deploy-source.sh` 保留。依赖清单中的 npm 和库路径记录的是构建时来源。

构建成功后默认保留最新 3 份发布目录，以及运行中、切换前和 `.native/previous` 标记的版本。可通过 `KEEP_RELEASES` 调整，最少 2 份。构建失败会清理当次目录，强制终止留下的半成品在下次成功发布时回收。发布后清理失败只发出提醒。

正常停服最多等待 10 秒，超时会强制停止 srvpro 并移除 `.native/running`。单独对启动脚本发 SIGKILL 可能留下占用锁的 Node 进程。先核对命令和工作目录再处理。使用 systemd 时可运行 `systemctl --user stop ygopro-ftd-mycard` 停止整个服务组。下次部署确认运行锁空闲后会清理遗留链接。

</details>

### Docker

以下命令假定 `srvpro` 正在运行。先保存当前镜像、端口快照和状态卷数据，再拉取更新、构建并验收。

```bash
(
  set -e
  umask 077
  unset GAME_PORT WS_PORT WS_BIND API_PORT API_BIND API_HOST_BIND FTD_IMAGE
  backup=".state/backup-$(date +%Y%m%d-%H%M%S)"
  mkdir "$backup"
  container=$(docker compose --env-file .state/mycard.env ps -q srvpro)
  test -n "$container"
  previous_image="ygopro-ftd-mycard:$(basename "$backup")"
  docker tag "$(docker inspect --format '{{.Image}}' "$container")" "$previous_image"
  cp .state/mycard.env "$backup/mycard.env"
  docker compose --env-file .state/mycard.env stop srvpro
  docker cp "$container:/opt/408/state" "$backup/"
  printf '备份目录 %s\n' "$backup"
  git pull --ff-only
  bash deploy.sh
  bash verify.sh
)
```

回退时将 `backup` 改为上一步输出的目录。在干净的 Shell 中执行，避免旧环境变量覆盖端口和镜像。以下命令复用现有卷。如需恢复配置或录像，请先停服并从 `$backup/state/` 恢复。

```bash
(
  set -e
  umask 077
  backup='.state/backup-替换为实际备份时间'
  unset GAME_PORT WS_PORT WS_BIND API_PORT API_BIND API_HOST_BIND FTD_IMAGE
  original_image=$(sed -n 's/^FTD_IMAGE=//p' "$backup/mycard.env")
  test -n "$original_image"
  docker tag "ygopro-ftd-mycard:$(basename "$backup")" "$original_image"
  docker compose --env-file "$backup/mycard.env" up -d --no-build --wait srvpro
  cp "$backup/mycard.env" .state/mycard.env.rollback
  mv -f .state/mycard.env.rollback .state/mycard.env
  bash verify.sh
)
```
