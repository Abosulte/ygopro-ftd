# 408 普通与先攻抽卡合服

客户端连接 TCP **4088**。双方输入相同的完整房间密码。起手保持五张，FTD 让先攻玩家在自己的第一个抽卡阶段按房间抽卡数抽牌。

| 密码 | 房规 |
| --- | --- |
| `111` | 大师规则 2020，先攻首回合不抽 |
| `FTD#111` | 大师规则 2020，先攻首回合抽 |
| `FTD,M#111` | 比赛模式，每小局启用 FTD |
| `T,FTD#123` | 双打，先攻首回合抽 |
| `MR1#111` | 原版大师规则 1，自身规则允许先攻首抽 |

FTD 为井号前的独立参数，沿用上游英文或中文逗号、大小写处理。普通房、比赛及双打可以同时运行。客户端播放 FTD 的 YRP 录像需要支持选项位 `0x200` 的内核和相同的卡库、脚本。

## 部署

Linux 主机需要 Bash、Git、Python 3、flock、Docker Engine 与支持 `up --wait` 的 Compose v2，且能访问 GitHub、Moenext、npm、Debian、Lua 与容器镜像源。

```bash
git clone https://github.com/Abosulte/ygopro-ftd
cd ygopro-ftd
bash deploy.sh
bash verify.sh
```

首次构建会从源码编译 WASM。部署结束打印 TCP、WebSocket 和本机 API 端口。默认 TCP 4088，WS 从 7912、API 从 7922 向两侧选空闲端口。Angelus、PostgreSQL、WindBot 走 Compose 内网。首次与旧服并行验收可执行 `GAME_PORT=14088 bash deploy.sh`，切换时执行 `GAME_PORT=4088 bash deploy.sh`。端口由旧服占用时部署会报错，请等旧房结束再切换。已有旧服与代理的停止、切流及数据迁移由服主安排。

`expansions/` 指向本次成功部署的资源快照，包含 TTT-MIX 的完整 script 目录和 lflist.conf。每次部署同步 main，记录资源提交于 `.state/build-*/ttt`。基础 cards.cdb 来自 408 分支的 408.cdb，基础禁限表来自同一提交，基础脚本来自 Angelus 官方脚本库。上游用 expansions 读取扩展。服务配置见 compose.yaml，可在 srvpro2 的 environment 加入上游配置。数据库密码保存在权限受限的 .env，持久数据使用 Compose 命名卷。

## 验收和运维

`bash verify.sh` 使用镜像中编译后的房间解析器检查密码与录像位，再在正在运行的 Angelus 创建独立测试对局，按第一回合到主要阶段前的抽卡消息核对抽卡数。TCP 验收脚本还会分别在两类房间开局、断开当前玩家连接、用原卡组重进，检查恢复后的双方手牌数与操作请求，并投降结束。默认重连时限 180 秒，普通身份按同一 IP 和玩家名识别，有 vpass 时使用相应身份键。客户端联调时在普通与 FTD 房各打到首回合，使用原玩家名、房间密码和同一卡组断线重进，核对手牌、回合和剩余时间。比赛检查第二局，双打检查四个座位，结束后用支持 FTD 的客户端回放。重连沿用 srvpro2，服务重建前应等对局结束。

```bash
docker compose ps
docker compose logs --tail 100 srvpro2 angelus
git pull --ff-only
bash deploy.sh
bash verify.sh
```

## 跟进上游

upstream.lock 固定 srvpro2、Angelus、nanahira 内核、脚本、基础游戏资源及 408 卡库的提交。升级时从各自分支更新对应 SHA，重新部署并验收。srvpro2、Angelus 和内核各有一份可审阅的 git patch，源码上下文不匹配时构建会失败。旧部署目录和数据库卷会保留；升级前备份 .env、命名卷及对应构建快照。

srvpro2 的房间解析器注册 FTD，开局 registry 把每房开关传给 Angelus。Angelus 将开关映射为内核选项 0x200；YRP 写同一选项。开局数据也随上游 startBody 保存。内核的抽卡数计算和回合处理同时识别该位。此结构跟随 Angelus 官方 Dockerfile 的编译器、Lua 和 WASM 包装器版本。

[官方 srvpro2](https://code.moenext.com/nanahira/srvpro2) · [Angelus](https://code.moenext.com/nanahira/ygoangelus) · [内核](https://code.moenext.com/nanahira/ygopro-core) · [408 卡库](https://github.com/Abosulte/ygopro-scripts/tree/408) · [TTT-MIX](https://github.com/MasterYuten/ygo_TTT-MIX/tree/main/TTT-MIX) · [旧版服务器及客户端补丁归档](https://github.com/Abosulte/ygopro-ftd/tree/d217d38e5e2a17365af3774d7741db2d1badc3bd)

## 客户端产物

三个仓库的默认 ftd 分支都只保留 Build FTD 工作流。每六小时检查上游，发现变更后自动同步并构建；也支持手动重建。[经典客户端](https://github.com/Abosulte/ygopro/actions/workflows/build-ftd.yml)、[标准内核](https://github.com/Abosulte/ygopro-core/actions/workflows/build-ftd.yml)、[nanahira 内核](https://github.com/Abosulte/ygopro-core-nanahira/actions/workflows/build-ftd.yml)。合服使用 nanahira 内核，精确回放还需要同版脚本和卡库。

完整的无 Docker 源码构建、systemd 开机启动、升级与回退见 [Linux 原生源码部署](SOURCE-DEPLOY.md)。
