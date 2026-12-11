## Linux 原生源码部署

此路径面向 Debian 13（trixie）x86_64 或 arm64。在普通用户目录独立构建 srvpro2、Angelus、nanahira ocgcore WASM、Premake、Lua 和 WindBot，使用系统 PostgreSQL 二进制启动专属数据库。首次编译需要可访问 GitHub、Moenext、npm、nodejs.org 和 lua.org。建议给构建目录预留 8 GB 以上空间。Compose 与原生实例并行时请用两个独立克隆和不同游戏端口。

### 1. 安装构建工具

以管理员身份执行一次。PostgreSQL 客户端和服务端版本应一致。系统 PostgreSQL 如已有其他实例可以继续使用，合服创建自己的数据目录。

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates curl python3 build-essential emscripten uuid-dev libssl-dev xz-utils unzip util-linux mono-devel postgresql postgresql-client libpq-dev
```

### 2. 用游戏服账户构建

```bash
git clone https://github.com/Abosulte/ygopro-ftd.git
cd ygopro-ftd
bash deploy-source.sh
bash native/run.sh
```

`deploy-source.sh` 复用 Compose 的源码提交和补丁，并校验 Node 26.15.0 与 Lua 5.4.9 下载包。源码、编译中间文件及产物都在 `.native/release-*/`，`.native/current` 在完整构建后指向新版本。可通过 `JOBS=2 bash deploy-source.sh` 限制内核并行编译数。项目根目录的 `expansions/` 指向当前 408 实际读取的 TTT-MIX 脚本和禁限表。

启动器在前台运行并输出实际端口。TCP 默认 4088，WS、API、Angelus 和 WindBot 分别从 7912、7922、3001 和 2399 附近选空闲端口。API、Angelus、WindBot 只监听本机；PostgreSQL 使用独立的 Unix socket 目录和操作系统账户身份认证。首轮并行测试可运行 `GAME_PORT=14088 bash native/run.sh`。按 Ctrl+C 会结束该实例的四个子进程。另开终端验证实际对局和重连：

```bash
cd ygopro-ftd
bash native/verify.sh
```

### 3. 注册开机启动

在前台实例结束后，用同一游戏服账户执行。以下命令假设克隆位于 `~/ygopro-ftd`；其他路径请改 WorkingDirectory 和 ExecStart。

```bash
mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/ygopro-ftd.service <<'UNIT'
[Unit]
Description=408 YGOPro FTD server
After=network.target

[Service]
Type=simple
WorkingDirectory=%h/ygopro-ftd
ExecStart=/bin/bash %h/ygopro-ftd/native/run.sh
Restart=on-failure
RestartSec=5
TimeoutStopSec=90
UMask=0077

[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now ygopro-ftd
sudo loginctl enable-linger "$(id -un)"
journalctl --user -u ygopro-ftd -f
```

### 4. 升级、备份与回退

更新前记下 `readlink -f .native/current`，保留当时的仓库提交和旧构建目录。备份时先停止服务，再一起复制 `.native/postgres`、`.native/data` 和 `.native/ports`。PostgreSQL 跨大版本迁移需使用对应版本的 pg_dump/pg_restore 或 pg_upgrade。

```bash
git pull --ff-only
bash deploy-source.sh
# 等活跃对局结束后再切换进程
systemctl --user restart ygopro-ftd
bash native/verify.sh
```

回退时停止服务，将 `.native/current` 重新指向已记录的旧构建，配套使用旧提交的启动脚本。发生数据库结构迁移时一并恢复升级前的数据库备份，再启动验证。Docker 版使用独立命名卷；切换安装方式时另行导出、导入需要保留的录像数据。
