# YGOPro FTD 合服

[![集成测试](https://github.com/Abosulte/ygopro-ftd/actions/workflows/integration.yml/badge.svg?branch=main)](https://github.com/Abosulte/ygopro-ftd/actions/workflows/integration.yml)
[![License](https://img.shields.io/badge/license-GPL--2.0-blue.svg)](LICENSE)

在同一个 YGOPro 服务端开普通房、先攻抽卡房、比赛和双打房。FTD（First Turn Draw）按房间启用。默认双方起手仍为 **5 张**，开启 FTD 后，先攻在第一个抽卡阶段抽 1 张。

[加入房间](#加入房间) · [客户端与回放](docs/clients.md) · [快速部署](#快速部署) · [升级和回退](#升级和回退) · [架构与开发](docs/architecture.md)

## 加入房间

使用协议 **4962**（`0x1362`）的客户端，连接服主提供的地址和 TCP 端口（默认 **4088**）。所有玩家填写**完全相同的房间密码**，包括 `#` 前面的参数。

| 房间密码 | 模式 | 先攻第一次抽卡阶段 |
| --- | --- | --- |
| `111` | 普通单局，大师规则 2020 | 不抽 |
| `FTD#111` | 先攻抽卡单局 | 抽 1 张 |
| `FTD,M#111` | 三局两胜 | 每小局抽 1 张 |
| `T,FTD#123` | 四人双打 | 先攻队首回合抽 1 张 |
| `MR1#111` | 大师规则 1 | 规则本身允许抽 1 张 |
| `AI#Chaos408` | 与 WindBot 对战 | 按 AI 房规执行 |

`111` 与 `FTD#111` 是两个独立房间。房规只取第一个 `#` 前的独立参数，支持大小写和中英文逗号，如 `ftd，t#123`。`FTD`、`NOTFTD#111`、`M#FTD` 均不会开启先攻抽卡。

需要现场选牌组卡时，请连接 [2Pick 轮抽服](https://github.com/Abosulte/ygopro-2pick-408)（默认 4082）。

### 禁限表和区域规则

| 房间密码 | 禁限表 |
| --- | --- |
| `111` 或 `LF1#111` | 2006.3.1 |
| `LF2#111` | 2005.4.1 TCG |
| `LF3,FTD#111` | 2007.9.1，同时开启先攻抽卡 |
| 从 `LF4#111` 开始 | mycard 原版禁限表，顺序由锁定版本决定 |

`LF` 只选择禁限表。卡片能否使用还取决于发行范围和组卡规则。srvpro 支持 `NC` 跳过卡组检查、`NF` 关闭禁限表，正式比赛请约定并核对完整房规。

所有房间都通过 [special.lua](expansions/script/special.lua) 禁用两个共享额外怪兽区。主怪兽区保留，其他召唤条件仍由大师规则与卡片效果决定。

## FTD 补丁使用指南

联机时由服务器执行房规。播放 YRP2 录像时，客户端内核需要识别 `0x8000`（先攻首抽）和 `0x4000`（禁用额外怪兽区），并加载匹配的卡库、基础脚本、扩展脚本和区域规则。升级前的录像请使用对应的旧版补丁。

MDPro3 从适配其内核的发布页下载同一版本的 `ocgcore-windows-ftd.zip` 和 `MDPro3-FTD-Replay-Rule.ypk`。按下方指南替换 DLL，并把整个 YPK 文件放进 `MDPro3.exe` 同级的 `Expansions/`。下载入口见 [mycard 内核](https://github.com/Abosulte/ygopro-core/releases)和 [nanahira 内核](https://github.com/Abosulte/ygopro-core-nanahira/releases)。

[下载内核和安装补丁](docs/clients.md) · [经典 YGOPro、YGOPro2 与 MDPro3 回放配置](docs/clients.md#播放合服录像)

## 快速部署

以下两种方式共用 [构建脚本](native/build.sh) 和 [上游版本锁](upstream.lock)。首次构建需联网访问 GitHub、npm 及所需依赖的上游下载站。对外开放游戏 TCP 端口即可，管理 HTTP 默认仅供本机访问。

| 方式 | 所需环境 | 日常管理 |
| --- | --- | --- |
| [Docker](#docker-一键部署) | Linux、Git、Bash、`flock`、Docker Engine、支持 `--wait` 的 Compose v2 | [Docker 开机自启](#docker-开机自启)，状态保存在命名卷中 |
| [Linux 原生](#linux-原生源码部署) | Debian 12 或 Ubuntu 22.04 / 24.04，x86_64 或 aarch64 | 前台或 [systemd 用户服务开机自启](#systemd-用户服务开机自启) |

### Docker 一键部署

运行账号需要能调用 Docker。默认在本机构建，需访问 Docker Hub 和 Debian 软件源。脚本先在独立容器试跑，再切换正式服务。

```bash
git clone https://github.com/Abosulte/ygopro-ftd.git
cd ygopro-ftd
bash deploy.sh && bash verify.sh
```

Linux amd64 也可在仓库根目录直接拉取测试通过的镜像，跳过本机构建。首次拉取需有[镜像读取权限](docs/operations.md#docker-配置)。

```bash
FTD_PREBUILT=ghcr.io/abosulte/ygopro-ftd:main bash deploy.sh && bash verify.sh
```

在仓库根目录执行 `docker compose --env-file .state/mycard.env ps`，检查 `srvpro` 为 `healthy`。更改端口、查看日志或恢复端口快照见 [Docker 配置](docs/operations.md#docker-配置)。

#### Docker 开机自启

[Compose 配置](compose.yaml) 已为 `srvpro` 设置 `restart: unless-stopped`。使用系统级 Docker Engine 和 systemd 时，首次部署后执行以下命令。两服共用同一台主机时只需设置一次。

```bash
sudo systemctl enable --now docker.service containerd.service
systemctl is-enabled docker.service containerd.service
```

两项都应显示 `enabled`。主机重启后，在仓库根目录运行 `docker compose --env-file .state/mycard.env ps srvpro`，确认恢复为 `healthy`。手动停止或删除的容器不会随主机启动，需执行 `docker compose --env-file .state/mycard.env up -d --no-build --wait srvpro` 恢复。

### Linux 原生源码部署

管理员一次性安装基础工具。与 2Pick 一样，引擎需要 **CMake 3.20+**。WindBot 还需 Mono。Ubuntu 需要启用 Universe。

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates curl python3 xz-utils util-linux \
  build-essential cmake mono-devel mono-xbuild
```

用普通服务账号先检查依赖，再构建并在前台启动。预检只打印依赖计划，不切换运行版本。

```bash
git clone https://github.com/Abosulte/ygopro-ftd.git
cd ygopro-ftd
CHECK_ONLY=1 bash deploy-source.sh &&
  bash deploy-source.sh &&
  bash native/run.sh
```

另开终端进入同一仓库，运行 `bash native/verify.sh`。验收后按下方步骤配置开机自启。

| `DEPS_MODE` | 原生部署的依赖策略 |
| --- | --- |
| `auto`（默认） | 优先使用系统 Node.js 与 npm、Lua、liblzma、SQLite 和 libevent。逐项检测，只为缺失或不兼容的组件使用自带版本 |
| `bundled` | 使用项目固定并校验的版本，推荐生产服长期使用 |
| `system` | 仅使用系统提供的受管依赖，检测不通过时停止 |

例如 `DEPS_MODE=bundled bash deploy-source.sh`。每次构建的版本和来源保存在 `.native/current/dependencies.txt`。服务重启沿用已发布的 Node 和引擎库。[依赖检查、缓存和固定生产配置](docs/operations.md#原生依赖模式)

#### systemd 用户服务开机自启

先在运行 `bash native/run.sh` 的终端按 Ctrl+C 停止前台实例。用原服务账号登录，以下命令假定仓库在 `~/ygopro-ftd`。其他目录请修改下方两处路径。已有同名服务时保留原文件，核对路径和[自定义端口](docs/operations.md#systemd-用户服务)后跳到启用步骤。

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
```

在服务账号的终端执行以下命令。第一条用管理员权限开启 `linger`，让服务在主机启动后无需登录即可运行。其余命令用服务账号执行。

```bash
sudo loginctl enable-linger "$(id -un)"
systemctl --user daemon-reload
systemctl --user enable --now ygopro-ftd-mycard.service
systemctl --user is-enabled ygopro-ftd-mycard.service
systemctl --user is-active ygopro-ftd-mycard.service
loginctl show-user "$(id -un)" -p Linger
```

最后三条应依次显示 `enabled`、`active` 和 `Linger=yes`。主机重启后，在仓库根目录运行 `bash native/verify.sh` 验收入房和回放。排查启动失败时查看 `journalctl --user -u ygopro-ftd-mycard.service -b --no-pager`。

## 验证、管理和录像

| 常用操作 | Docker | Linux 原生 |
| --- | --- | --- |
| 对局及录像验收 | `bash verify.sh` | `bash native/verify.sh` |
| 配置和管理账户 | 容器内 `/opt/408/state/config/` | `.native/mycard/config/` |
| 服务端录像 | 容器内 `/opt/408/state/replays/` | `.native/mycard/replays/` |

验收会开设真实房间并生成测试录像，建议在玩家接入前运行。默认游戏端口 **4088**、Neos **7912**、管理 HTTP **7922**、本地 WindBot **2399**。首次启动会生成随机管理密码。

[调整端口](docs/operations.md#监听与端口) · [查看管理账户](docs/operations.md#配置与存档) · [录像保留策略](docs/operations.md#录像保留) · [验收样例](docs/validation.md)

## 升级和回退

重启会中断对局。请等待房间结束并备份状态，保留上一个可用版本。

- **原生部署**可先在服务运行时构建新版，再停服、备份、切换和验收。[原生升级与回退命令](docs/operations.md#linux-原生)
- **Docker 部署**需一并保存旧镜像、端口快照和数据卷。脚本自动回退只恢复镜像和容器配置。[Docker 升级与回退命令](docs/operations.md#docker)

## 开发与贡献

[架构说明](docs/architecture.md) 记录房规解析、录像标记、上游补丁与自动更新流程。提交房规变更时，请同时检查普通房与 FTD 房、实战和录像。报告问题时请附提交版本、部署方式、完整房规与脱敏日志。

网关基于 [mycard/srvpro](https://github.com/mycard/srvpro)，服务端与全卡库来自 [mycard/ygopro](https://github.com/mycard/ygopro/tree/server)，配套使用 [决斗内核](https://github.com/mycard/ygopro-core)、[基础脚本](https://github.com/mycard/ygopro-scripts) 和 [WindBot](https://github.com/mycard/windbot)。[TTT-MIX](https://github.com/MasterYuten/ygo_TTT-MIX/tree/main/TTT-MIX) 提供优先加载的扩展脚本与禁限表。禁限表可先于服务端卡库更新，[暂未收录的卡号仍保留在原表中](docs/architecture.md#禁限表与服务端卡库的更新时间差)。

项目许可证见 [GNU GPL v2](LICENSE)。
