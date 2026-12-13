# YGOPro 普通房与先攻抽卡合服 · mycard/srvpro

[FTD 补丁使用指南](#ftd-补丁使用指南) · [Docker 部署](#docker-一键部署) · [Linux 原生部署](#linux-原生源码部署) · [验证、管理和录像](#验证管理和录像) · [升级和回退](#升级和回退)

同一个 TCP 端口可同时开普通、FTD、比赛和双打房。默认端口 **4088**。双方填写**完全相同的房间密码**，包括井号前的参数。普通房与 FTD 房可以使用同一个数字后缀。

| 房间密码 | 规则 | 先攻第一次抽卡阶段 |
| --- | --- | --- |
| `111` | 大师规则 2020 | 不抽 |
| `FTD#111` | 大师规则 2020 | 抽 1 张 |
| `FTD,M#111` | 比赛 | 每小局抽 1 张 |
| `T,FTD#123` | 四人双打 | 先攻队首回合抽 1 张 |
| `MR1#111` | 大师规则 1 | 规则本身允许抽 1 张 |

起手仍是 5 张。房规区必须用 `#` 与房名分隔，无井号的名称走普通房名处理。`FTD` 只匹配第一个 `#` 前的独立参数，支持中英文逗号和大小写，如 `ftd，t#123`。`FTD`、`NOTFTD#111`、`M#FTD` 都不启用该选项。`AI#Chaos408` 可呼叫 WindBot。

## FTD 补丁使用指南

在线打牌由服务器执行规则。客户端需要兼容协议 `0x1362`。本合服的 YRP2 用 `0x200` 表示先攻首抽，用 `0x400` 表示禁用额外怪兽区。回放时内核会重算决斗，需要匹配版本的卡库和脚本。

| 下载入口 | 选择的产物 | 适用范围 |
| --- | --- | --- |
| [经典 YGOPro 构建](https://github.com/Abosulte/ygopro/actions) | 对应架构的 `YGOPro-windows-*` 和同次运行的 `ftd-replay-rule` | 自带配套 mycard 内核。配齐合服卡库和卡片脚本后可回放 `0x200`、`0x400` 录像。 |
| [mycard 独立核心构建](https://github.com/Abosulte/ygopro-core/actions) | `ocgcore-windows` 的 x86/x64 DLL，或 `ocgcore-linux` 的 x64 SO，以及 `ftd-replay-rule` | 适用于能动态加载相同 ABI 内核的客户端。核心跟随本合服版本锁；宿主需传入完整录像选项并提供配套资源。 |
| [nanahira 独立核心构建](https://github.com/Abosulte/ygopro-core-nanahira/actions) | Windows x64 `ocgcore-windows-ftd` 和 `ftd-replay-rule` | 适用于 ABI 匹配的 nanahira 客户端。支持这两个选项位，跨内核精确重放 mycard 录像未经验证。 |

在 GitHub 登录后，到运行页底部的 **Artifacts** 下载。需要后续版本时，从各仓库的 Actions 选择 **ftd** 分支最近一次成功且有产物的构建。

### 安装补丁

- **经典 YGOPro**。解压对应架构的 Windows 产物，将 `YGOPro.exe` 重命名为 `YGOPro-先攻抽卡.exe`，放入现有客户端根目录，双击即可启动。原有的 `YGOPro.exe` 可以继续保留。
- **YGOPro2 或 MDPro3**。从上表两个独立核心项目中选择与当前客户端内核、ABI 和位数匹配的 `ocgcore.dll`。先关闭客户端并备份原 DLL，再用下载的 DLL 替换下表中的文件。若客户端无法启动，可恢复原 DLL。

| 客户端 | 要替换的文件 |
| --- | --- |
| YGOPro2 | `YGOPro2\YGOPro2_Data\Plugins\ocgcore.dll` |
| MDPro3 | `MDPro3\MDPro3_Data\Plugins\x86_64\ocgcore.dll` |

### 播放合服录像

带 `0x400` 的录像需要加载 `special.lua`。从补丁同一次构建的 `ftd-replay-rule` 产物中解出该脚本，按下表安装。各路径均相对于对应客户端的 `.exe` 所在目录。

| 客户端 | `special.lua` 安装位置 |
| --- | --- |
| 经典 YGOPro | `expansions\script\special.lua`。在 `system.conf` 中设定 `prefer_expansion_script = 1`。 |
| YGOPro2 | `expansions\script\special.lua`。`expansions` 与 `YGOPro2_Data` 同级。 |
| MDPro3 | 将脚本打包为 `Expansions\MDPro3-FTD-Replay-Rule.ypk`，包内路径为 `expansions/script/special.lua`。回放读取器从已挂载的压缩包查找该脚本，单独放置散文件不会被读取。 |

MDPro3 的 `.ypk` 制作方法：在临时目录中创建 `expansions\script\` 并放入 `special.lua`，用 ZIP 格式压缩整个 `expansions` 文件夹，再将压缩包改名为 `MDPro3-FTD-Replay-Rule.ypk`。打开压缩包确认顶层是小写的 `expansions`，且 `special.lua` 位于它下面的 `script` 中。将 `.ypk` 放进 `MDPro3.exe` 同级的 `Expansions\`，然后重启客户端。可与已有的 `TTT-MIX.ypk` 并存。

回放还需要与录像配套的 `cards.cdb`、基础脚本和 TTT-MIX 扩展脚本，可从合服部署的资源目录取得。经典 YGOPro 将录像放入 `replay/`。独立内核要求宿主把完整的录像选项传给 `start_duel`。没有 `0x400` 的历史录像按原规则回放，请使用该录像配套的内核和资源。

三个项目每六小时检查更新。经典客户端跟随 Fluorohydride 客户端及合服资源，mycard 独立核心跟随合服的版本锁和补丁，nanahira 独立核心从 GitHub 镜像检查更新。nanahira 切换镜像时确认其包含锁定提交 `db8450d`，且同步只接受当前基线的后继提交。 [nanahira GitHub 镜像](https://github.com/purerosefallen/ygopro-core/tree/master)

## 卡库、脚本和禁限表

卡库是 [mycard/ygopro 的 server 分支](https://github.com/mycard/ygopro/tree/server) 随版本提供的官方全卡库 `cards.cdb`。基础脚本与内核沿用该提交的两个子模块。只从 [TTT-MIX](https://github.com/MasterYuten/ygo_TTT-MIX/tree/main/TTT-MIX) 取 `script/` 和 `lflist.conf`。两者仅安装到 `ygopro/expansions/script/` 和 `ygopro/expansions/lflist.conf`。原始 `ygopro/script/`、`ygopro/lflist.conf` 与 `ygopro/cards.cdb` 均原样保留。引擎优先查找扩展脚本，找不到时使用基础脚本。禁限表也是扩展在前、原表在后。

| 选择方式 | 使用的禁限表 |
| --- | --- |
| 默认或 `LF1#111` | 2006.3.1 |
| `LF2#111` | 2005.4.1 TCG |
| `LF3,FTD#111` | 2007.9.1，开启首抽 |
| `LF4#111` 起 | mycard 原版禁限表，顺序以所锁版本为准 |

卡片能否使用由所选禁限表、卡片发行范围和组卡规则共同判定。`LF` 只选表，沿用 srvpro 的其他房规。上游允许指定 `NC` 跳过卡组检查、`NF` 关闭禁限表，AI 房也有自己的规则。公开约战请约定完整密码，正式赛事需限制可用房规。

## 额外怪兽区域

所有房间均通过 [special.lua](expansions/script/special.lua) 禁用双方视角下的两个共享额外怪兽区域。普通、FTD、比赛和双打使用同一条规则，主怪兽区保留，其他召唤条件仍由当前大师规则和卡片效果决定。构建将脚本安装到 `ygopro/expansions/script/special.lua`，每小局开局时加载一次。规则参考 [408 轮抽服的实现](https://github.com/Abosulte/ygopro-2pick-408/blob/main/port_2pick.py)。

新建 YRP2 通过 `0x400` 标记录像需要这条规则，与 FTD 的 `0x200` 独立。内核只在收到 `0x400` 时加载该脚本，因此旧录像继续按原规则解析。各客户端的资源安装位置见[播放合服录像](#播放合服录像)。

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

在 Linux 主机上准备 Git、Bash、`flock`、Docker Engine 和支持 `up --wait` 的 Docker Compose v2。运行账户需要能调用 Docker。构建需访问 Docker Hub、Debian 软件源、GitHub、nodejs.org、lua.org 和 npm。

首次部署直接克隆 GitHub 默认分支，构建并启动服务，随后执行验收。

```bash
git clone https://github.com/Abosulte/ygopro-ftd.git
cd ygopro-ftd
bash deploy.sh && bash verify.sh
```

已有本项目的 Git 工作区时，在仓库根目录运行最后一行即可。默认通过服务器 IP 或域名的 TCP **4088** 端口连接。如果从公网访问，请按需放行游戏端口。默认管理端口仅绑定宿主机回环地址。

| 项目 | 默认值 | 用途 |
| --- | --- | --- |
| `GAME_PORT` | 4088 | 客户端 TCP |
| `WS_PORT` | 7912 | srvpro 的 Neos WebSocket |
| `API_PORT` | 7922 | srvpro HTTP 管理接口 |
| `API_BIND` | 127.0.0.1 | 管理接口的宿主机 IPv4 绑定地址，默认仅本机访问 |
| `JOBS` | 4 | 编译并行度 |

并行验收时三个端口都要避开旧服。部署脚本仅在新容器健康后更新 `.state/mycard.env`。切换失败时尝试恢复原镜像和端口；自动恢复失败时保留 `.state/mycard.env.next` 供排查。如果已有容器但环境文件丢失，部署会在构建或修改容器前停止。用 `docker compose --env-file /dev/null ps -a` 和 `docker inspect <容器 ID>` 核对实际镜像与端口后恢复该文件。本版端口固定，冲突时需指定空闲端口。新 Compose 项目名为 `ygopro-ftd-mycard`，单独使用 `state` 命名卷。

```bash
GAME_PORT=14088 WS_PORT=17912 API_PORT=17922 JOBS=2 bash deploy.sh
bash verify.sh
docker compose --env-file .state/mycard.env ps
docker compose --env-file .state/mycard.env logs --tail 100 srvpro
# 等旧服房间结束、释放端口后切换
GAME_PORT=4088 WS_PORT=7912 API_PORT=7922 bash deploy.sh
```

## Linux 原生源码部署

目标环境为 Debian 12、Ubuntu 22.04 或 Ubuntu 24.04，Linux x86_64 / aarch64。Ubuntu 需启用 Universe。管理员一次性安装依赖。

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates curl python3 xz-utils util-linux \
  build-essential cmake libsqlite3-dev libevent-dev mono-devel mono-xbuild
```

使用普通服务账户克隆项目并在仓库根目录构建。已克隆时进入仓库后执行最后一行。构建脚本会下载并校验 Node.js、Lua 和 XZ Utils 5.8.5，并为服务器和录像验证工具静态链接 liblzma。系统仍需 `xz-utils` 命令用于解包。

```bash
git clone https://github.com/Abosulte/ygopro-ftd.git
cd ygopro-ftd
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

默认构建会生成 `check-core`。开发时可指定 `BUILD_TESTING=OFF` 只构建服务端组件，此时完整验收需要重新启用该工具。直接用系统 liblzma 配置 CMake 时，缺少 `LZMA1EXT` 会提示并跳过工具，仍可编译服务器。

两种安装均使用同一套依据默认房规、禁限表、管理员账户和录像设置的验收。自定义实例可使用独立的默认配置环境做回归。全量卡片脚本初始化检查在每次构建时运行。需要独立复查运行环境时，使用 `AUDIT_CARDS=1 bash verify.sh` 或 `AUDIT_CARDS=1 bash native/verify.sh`。默认使用随机后缀，创建真实房间并留下测试录像。仅在隔离验收环境中使用 `EXACT_ROOMS=1 bash verify.sh` 或 `EXACT_ROOMS=1 bash native/verify.sh`，这会占用表中的示例房名。请先于玩家接入执行。

- 验证端口、管理接口房间列表、并发开房、五张起手、第一回合到主阶段的抽卡消息、比赛第二局、四人双打和观战。
- 普通与 FTD 房断开当前玩家，按原身份、密码、卡组重进，核对手牌和待操作消息。默认重连窗口 180 秒。普通远程身份依赖原 IP 与玩家名，代理和认证场景沿用上游逻辑。
- 验证默认表拒绝冰霜腕龙、第三表允许该卡，区分禁限表错误与缺卡错误。检查服务器存档与客户端收到的 YRP 逐字节一致，重放种子、卡组及全部操作。额外以 `DR35` 将牌库抽空，核对录像胜方与胜因。最后检查 WindBot 能进房并准备。
- 直接在客户端验收录像时，将一份 FTD YRP 放入配套客户端的 `replay/`，启用扩展脚本优先，观察双方起手 5 张，先攻在第一个抽卡阶段变成 6 张，再核对后续操作和结局。

早期 Windows 验收记录列出了样例录像的预期结果。当前 Compose、Debian 和 Ubuntu 的结果以集成工作流为准。 [样例验收记录](docs/validation.md) · [线上集成记录](https://github.com/Abosulte/ygopro-ftd/actions)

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

升级前等待对局结束，再停服和备份。重启会结束仍在进行的对局。同一主机保有旧 srvpro2 时，请保留其独立目录、配置和数据卷。下面的命令均在通过 Git 克隆的仓库根目录执行。

### Docker

升级前保存本次运行的镜像、端口配置和数据。示例假定 srvpro 已运行。

```bash
(
  set -e
  umask 077
  unset GAME_PORT WS_PORT API_PORT API_BIND FTD_IMAGE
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

需要回退时，将 `backup` 设为上一步输出的目录。在干净的 Shell 中执行，避免同名环境变量覆盖备份的端口或镜像。回退镜像默认继续使用现有命名卷。若需要恢复配置或录像数据，请停服后再从备份恢复。

```bash
(
  set -e
  umask 077
  backup='.state/backup-替换为实际备份时间'
  unset GAME_PORT WS_PORT API_PORT API_BIND FTD_IMAGE
  original_image=$(sed -n 's/^FTD_IMAGE=//p' "$backup/mycard.env")
  test -n "$original_image"
  docker tag "ygopro-ftd-mycard:$(basename "$backup")" "$original_image"
  docker compose --env-file "$backup/mycard.env" up -d --no-build --wait srvpro
  cp "$backup/mycard.env" .state/mycard.env.rollback
  mv -f .state/mycard.env.rollback .state/mycard.env
  bash verify.sh
)
```

### Linux 原生

每次在新目录构建，成功后才切换 `.native/current`，运行中的进程继续用旧版本。成功构建后默认保留最新三份发布目录，以及正在运行、切换前和 `.native/previous` 显式标记的版本。可通过 `KEEP_RELEASES` 调整，至少保留两份。失败的构建目录会清理，强制终止遗留的半成品会在下一次成功发布后回收。发布后的清理失败只报提醒。正常停服会给 srvpro 最多 10 秒响应停止信号，超时后强制停止并移除 `.native/running`。若只用 SIGKILL 终止启动脚本，Node 可能仍占用运行锁。此时先按命令和工作目录确认该实例的 PID，再结束该进程。使用上面的 systemd 服务时，`systemctl --user stop ygopro-ftd-mycard` 会停止服务组。强制终止留下的链接会在下次部署确认运行锁空闲后清理。以下命令使用前文的 systemd 用户服务。使用前台方式运行时，先通过启动终端停止实例，构建后用 `bash native/run.sh` 启动。

```bash
umask 077
readlink -f .native/current > .native/previous &&
  systemctl --user stop ygopro-ftd-mycard &&
  cp -a .native/mycard ".native/backup-$(date +%Y%m%d-%H%M%S)" &&
  git pull --ff-only &&
  bash deploy-source.sh &&
  systemctl --user start ygopro-ftd-mycard
```

待服务就绪后执行 `bash native/verify.sh`。如需回退，先确认 `.native/previous` 指向的目录还在，再切回该版本。

```bash
previous=$(cat .native/previous)
test -d "$previous" &&
  systemctl --user stop ygopro-ftd-mycard &&
  ln -s "$previous" .native/rollback &&
  mv -Tf .native/rollback .native/current &&
  systemctl --user start ygopro-ftd-mycard
```

涉及配置或数据库结构变化时，先停止服务再恢复相应备份。详见[实现和维护说明](docs/architecture.md)，包括依赖固定、定时更新 PR、升级冲突与客户端适配。
