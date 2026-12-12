# YGOPro 普通房与先攻抽卡合服 · mycard/srvpro

同一个 TCP 端口可同时开普通、FTD、比赛和双打房。默认端口 **4088**。双方填写**完全相同的房间密码**，包括井号前的参数。普通房与 FTD 房可以使用同一个数字后缀。

| 房间密码 | 规则 | 先攻第一次抽卡阶段 |
| --- | --- | --- |
| `111` | 大师规则 2020 | 不抽 |
| `FTD#111` | 大师规则 2020 | 抽 1 张 |
| `FTD,M#111` | 比赛 | 每小局抽 1 张 |
| `T,FTD#123` | 四人双打 | 先攻队首回合抽 1 张 |
| `MR1#111` | 大师规则 1 | 规则本身允许抽 1 张 |

起手仍是 5 张。房规区必须用 `#` 与房名分隔，无井号的名称走普通房名处理。`FTD` 只匹配第一个 `#` 前的独立参数，支持中英文逗号和大小写，如 `ftd，t#123`。`FTD`、`NOTFTD#111`、`M#FTD` 都不启用该选项。`AI#Chaos408` 可呼叫 WindBot。

**客户端和录像必须配套。** 当前协议版本为 `0x1362`。FTD 对局使用自定义决斗选项 `0x200`，请使用支持此位的客户端。播放 FTD 的 YRP 必须使用支持同一选项的内核，复现历史录像还应保留当时的卡库和脚本。未适配的内核可能从首回合开始不同步。服务端升级不会自动升级客户端。

## 卡库、脚本和禁限表

卡库是 [mycard/ygopro 的 server 分支](https://github.com/mycard/ygopro/tree/server) 随版本提供的官方全卡库 `cards.cdb`。基础脚本与内核沿用该提交的两个子模块。只从 [TTT-MIX](https://github.com/MasterYuten/ygo_TTT-MIX/tree/main/TTT-MIX) 取 `script/` 和 `lflist.conf`。两者仅安装到 `ygopro/expansions/script/` 和 `ygopro/expansions/lflist.conf`。原始 `ygopro/script/`、`ygopro/lflist.conf` 与 `ygopro/cards.cdb` 均原样保留。引擎优先查找扩展脚本，找不到时使用基础脚本。禁限表也是扩展在前、原表在后。

| 选择方式 | 使用的禁限表 |
| --- | --- |
| 默认或 `LF1#111` | 2006.3.1 |
| `LF2#111` | 2005.4.1 TCG |
| `LF3,FTD#111` | 2007.9.1，开启首抽 |
| `LF4#111` 起 | mycard 原版禁限表，顺序以所锁版本为准 |

卡片能否使用由所选禁限表、卡片发行范围和组卡规则共同判定。`LF` 只选表，沿用 srvpro 的其他房规。上游允许指定 `NC` 跳过卡组检查、`NF` 关闭禁限表，AI 房也有自己的规则。公开约战请约定完整密码，正式赛事需限制可用房规。

## 开源项目与致谢

| 上游项目 | 在本项目中的用途 |
| --- | --- |
| [mycard/srvpro](https://github.com/mycard/srvpro) | 房间管理、断线重连、观战、录像及管理接口 |
| [mycard/ygopro（server 分支）](https://github.com/mycard/ygopro/tree/server) | 原生决斗进程及其配套的全卡库、原版禁限表 |
| [mycard/ygopro-core](https://github.com/mycard/ygopro-core) | 原生决斗内核，本项目在此加入首回合抽卡选项 |
| [mycard/ygopro-scripts](https://github.com/mycard/ygopro-scripts) | 与决斗内核配套的基础卡片脚本 |
| [MasterYuten/ygo_TTT-MIX](https://github.com/MasterYuten/ygo_TTT-MIX/tree/main/TTT-MIX) | 安装在 `expansions/` 下的扩展脚本与禁限表 |
| [mycard/WindBot](https://github.com/mycard/windbot) | AI 对手与默认的 Chaos408 牌组 |

上述组件的提交版本记录在 [upstream.lock](upstream.lock)。构建还直接使用 [Node.js](https://nodejs.org/) 运行 srvpro、[Lua](https://www.lua.org/) 执行卡片脚本，以及 [Mono](https://www.mono-project.com/) 编译和运行 WindBot。

## GitHub 构建取源

构建直接从 [mycard/srvpro](https://github.com/mycard/srvpro)、[mycard/ygopro](https://github.com/mycard/ygopro/tree/server) 和 [mycard/WindBot](https://github.com/mycard/windbot) 获取版本锁指定的提交，校验完整 SHA 后应用本项目补丁。内核、基础脚本和 TTT-MIX 从各自的 GitHub 仓库取得。

定时更新只查询 GitHub 上的 mycard 和 TTT-MIX 上游分支。若分支落后于当前锁定提交或历史分叉，继续使用已锁版本。只有 GitHub 分支包含当前提交并继续向前推进时，才会生成候选版本。候选仍需通过构建和验收，再提交 PR。

## Docker 一键部署

在 Linux 上将源码包解压到新目录。若已经在本版本仓库根目录，直接执行最后两行。

```bash
unzip ygopro-ftd-mycard.zip
cd ygopro-ftd
bash deploy.sh
bash verify.sh
```

使用 Git 时请检出包含本改造的分支或提交。以下命令适用于改造已合入默认分支的情况。

```bash
git clone https://github.com/Abosulte/ygopro-ftd.git
cd ygopro-ftd
test -f native/upstream.py || { echo "请先检出 mycard 版本"; exit 1; }
bash deploy.sh
bash verify.sh
```

主机需要 Linux、Bash、flock、Docker Engine 和支持 `up --wait` 的 Compose v2。构建需访问 Docker Hub、Debian 软件源、GitHub、nodejs.org、lua.org 和 npm。构建会编译原生引擎及 WindBot，执行上游测试，并用内核检查卡片脚本初始化。容器以普通用户运行。

| 项目 | 默认值 | 用途 |
| --- | --- | --- |
| `GAME_PORT` | 4088 | 客户端 TCP |
| `WS_PORT` | 7912 | srvpro 的 Neos WebSocket |
| `API_PORT` | 7922 | srvpro HTTP 管理接口 |
| `API_BIND` | 127.0.0.1 | 管理接口默认仅供本机和本机反代使用 |
| `JOBS` | 4 | 编译并行度 |

并行验收时三个端口都要避开旧服。部署脚本仅在新容器健康后更新 `.state/mycard.env`。切换失败时尝试恢复原镜像和端口；自动恢复失败时保留 `.state/mycard.env.next` 供排查。如果已有容器但环境文件丢失，部署会在构建或修改容器前停止。用 `docker compose ps -a` 和 `docker inspect <容器 ID>` 核对实际镜像与端口后恢复该文件。本版端口固定，冲突时需指定空闲端口。新 Compose 项目名为 `ygopro-ftd-mycard`，单独使用 `state` 命名卷。

```bash
GAME_PORT=14088 WS_PORT=17912 API_PORT=17922 JOBS=2 bash deploy.sh
bash verify.sh
docker compose --env-file .state/mycard.env ps
docker compose --env-file .state/mycard.env logs --tail 100 srvpro
# 等旧服房间结束、释放端口后切换
GAME_PORT=4088 WS_PORT=7912 API_PORT=7922 bash deploy.sh
```

## Linux 原生源码部署

目标环境为 Debian 12 或 Ubuntu 24.04，Linux x86_64 / aarch64。Ubuntu 需启用 Universe。管理员一次性安装依赖。

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates curl python3 xz-utils util-linux \
  build-essential cmake libsqlite3-dev libevent-dev liblzma-dev mono-devel mono-xbuild
```

在普通服务账户的项目根目录构建并启动。无需另装 Node、Lua、PostgreSQL、Angelus 或 WASM 工具链。

```bash
bash deploy-source.sh && bash native/run.sh
```

另开终端进入同一目录执行 `bash native/verify.sh`。原生启动默认使用上表端口，另有仅监听本机的 `WINDBOT_PORT=2399`。原生端口环境变量每次启动生效，长期配置可写入 systemd。

```bash
GAME_PORT=14088 WS_PORT=17912 API_PORT=17922 WINDBOT_PORT=12399 bash native/run.sh
```

长期运行可使用以下用户服务。示例假设项目目录为 `~/ygopro-ftd`，先停止前台实例。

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

## 验证、管理和录像

两种安装均使用同一套测试。全量卡片脚本初始化检查在每次构建时运行。需要独立复查运行环境时，使用 `AUDIT_CARDS=1 bash verify.sh` 或 `AUDIT_CARDS=1 bash native/verify.sh`。默认使用随机后缀，创建真实房间并留下测试录像。仅在隔离验收环境中使用 `EXACT_ROOMS=1 bash verify.sh` 或 `EXACT_ROOMS=1 bash native/verify.sh`，这会占用表中的示例房名。请先于玩家接入执行。

- 验证端口、管理接口房间列表、并发开房、五张起手、第一回合到主阶段的抽卡消息、比赛第二局、四人双打和观战。
- 普通与 FTD 房断开当前玩家，按原身份、密码、卡组重进，核对手牌和待操作消息。默认重连窗口 180 秒。普通远程身份依赖原 IP 与玩家名，代理和认证场景沿用上游逻辑。
- 验证默认表拒绝冰霜腕龙、第三表允许该卡，区分禁限表错误与缺卡错误。检查服务器存档与客户端收到的 YRP 逐字节一致，重放种子、卡组及全部操作。额外以 `DR35` 将牌库抽空，核对录像胜方与胜因。最后检查 WindBot 能进房并准备。
- 直接在客户端验收录像时，将一份 FTD YRP 放入配套客户端的 `replay/`，启用扩展脚本优先，观察双方起手 5 张，先攻在第一个抽卡阶段变成 6 张，再核对后续操作和结局。

[本次原生验收记录](docs/validation.md)列出了测试环境、样例录像的预期结果和仍需在目标环境验证的项目。

初始配置来自 [config/default.json](config/default.json)。首次启动随机生成 `admin` 密码。升级启动时补齐配置中缺失的默认键，保留已有键值。默认模板缺失时，已有实例可用保存的配置启动，并跳过补齐。需要采用某个已有键的新默认值时，可先删除该键再重启。管理接口使用 srvpro 原有 `/api/getrooms`、`/api/message` 等路径，认证参数为 `username` 与 `pass`。密码会出现在查询串中，建议通过本机、SSH 隧道或受保护的反代访问，避免记录敏感查询串。认证和牌局历史不沿用旧 srvpro2 数据库。

| 数据 | Docker 容器内 | 原生部署 |
| --- | --- | --- |
| 运行设置和管理员 | `/opt/408/state/config/` | `.native/mycard/config/` |
| 服务端 YRP | `/opt/408/state/replays/` | `.native/mycard/replays/` |
| 日志、赛事卡组 | `/opt/408/state/{logs,decks}/` | `.native/mycard/{logs,decks}/` |
| 对局资源 | `/opt/408/srvpro/ygopro/` | `.native/running/srvpro/ygopro/` |

在可信终端查看首次生成的账户。`config.json` 可按上游参数调整，启动脚本管理各监听地址和端口。修改前先停服并备份。

```bash
# Docker
docker compose --env-file .state/mycard.env exec srvpro cat state/config/admin_user.json
# 原生
cat .native/mycard/config/admin_user.json
```

默认将完整 YRP 文件持久化。对于独立录像，启动时及每小时检查本版生成的 `ftd-local-*.yrp`，默认保留最近 30 天且最多 5000 份。`modules.local_replay_retention.max_days` 与 `max_files` 可分别设为 0 以停用该项限制。旧文件、错误诊断录像、赛事和数据库录像由管理员单独保存。比赛仍在结束后向玩家发送各局录像。启用上游云录像、对局日志检索及赛事后台时需按 [srvpro 上游](https://github.com/mycard/srvpro) 另配 MySQL、相应模块和管理员权限。当前部署不自动迁移旧数据库或开启公网后台。

内置 WindBot 默认监听回环地址。若单独部署 WindBot，可传入 `ServerBind=<私网地址>` 和 `ServerPort=<端口>`，并设置 srvpro 的 `modules.windbot.spawn=false`、`server_ip`、`port` 及 WindBot 能连接的 `my_ip`。`WINDBOT_PORT` 仅用于本地启动的机器人。远程端口由 `modules.windbot.port` 管理。通过私网和防火墙限制该接口的访问范围。

## 升级和回退

升级前先备份运行配置、录像及旧版本的资源和锁文件。下文的 `git pull --ff-only` 用于 Git 工作区。若采用源码包部署，将新包解压到临时目录，核对版本后复制项目文件到原路径，保留 `.state/` 和 `.native/`。停服或重建容器会中断正在进行的对局，断线重连不能跨进程重启恢复。旧 srvpro2 服务请保留独立目录、原始环境文件和数据库卷。

**Docker** 可先给旧镜像增加一个本地标签。以下命令在一次成功部署后执行。备份时等待房间结束并暂停服务，更新后再验收。

```bash
dc=(docker compose --env-file .state/mycard.env)
docker tag "$(docker inspect --format '{{.Image}}' "$("${dc[@]}" ps -q srvpro)")" ygopro-ftd-mycard:previous
"${dc[@]}" stop srvpro
"${dc[@]}" cp srvpro:/opt/408/state "./backup-$(date +%Y%m%d-%H%M%S)"
git pull --ff-only
bash deploy.sh && bash verify.sh
# 需要回退时用旧镜像，保留现有命名卷
FTD_IMAGE=ygopro-ftd-mycard:previous "${dc[@]}" up -d --no-build --wait
bash verify.sh
```

**原生** 每次在新目录构建，成功后才切换 `.native/current`，运行中的进程继续用旧版本。成功构建后默认保留最新三份发布目录，以及正在运行、切换前和 `.native/previous` 显式标记的版本。可通过 `KEEP_RELEASES` 调整，至少保留两份。失败的构建目录会清理，强制终止遗留的半成品会在下一次成功发布后回收。发布后的清理失败只报提醒。正常停服会给 srvpro 最多 10 秒响应停止信号，超时后强制停止并移除 `.native/running`。若只用 SIGKILL 终止启动脚本，Node 可能仍占用运行锁。此时先按命令和工作目录确认该实例的 PID，再结束该进程。使用上面的 systemd 服务时，`systemctl --user stop ygopro-ftd-mycard` 会停止服务组。强制终止留下的链接会在下次部署确认运行锁空闲后清理。记录旧目录，停服备份 `.native/mycard/`，切换时重启服务。回退可执行以下命令。

```bash
# 升级前记录
readlink -f .native/current > .native/previous
git pull --ff-only
bash deploy-source.sh
systemctl --user restart ygopro-ftd-mycard
bash native/verify.sh
# 需要回退时
ln -s "$(cat .native/previous)" .native/rollback
mv -Tf .native/rollback .native/current
systemctl --user restart ygopro-ftd-mycard
bash native/verify.sh
```

涉及配置或数据库结构变化时，先停止服务再恢复相应备份。详见[实现和维护说明](docs/architecture.md)，包括依赖固定、定时更新 PR、升级冲突与客户端适配。
