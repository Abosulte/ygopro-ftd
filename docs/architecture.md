# 实现和维护说明

## 从源项目提取的行为

研究基线为 [Abosulte/ygopro-ftd 的 01f32a9](https://github.com/Abosulte/ygopro-ftd/tree/01f32a9e6976e51e67150d4b4f764c3db7615d72)。该版本的 README、`upstream.lock`、`prepare.sh`、两套部署入口、Compose 配置和三个补丁共同确定了以下行为。

| 原有位置 | 负责的行为 | 本实现 |
| --- | --- | --- |
| srvpro2 房规、registry 和录像计算 | 解析一个房间的选项，开局和录像都带上它 | [srvpro.patch](../patches/srvpro.patch) 注册房规，在该房间的本地子进程设置开关 |
| Angelus Worker | 把开关变成决斗选项，和规则、双打、洗牌选项合并 | [ygopro.patch](../patches/ygopro.patch) 在开局前编码种子，原样传递官方选项 |
| nanahira WASM 内核 | 同时影响抽卡数查询和真正的规则抽卡 | [core.patch](../patches/core.patch) 将规则判断集中到 mycard 原生内核的 `get_draw_count` |
| WindBot、PostgreSQL 和管理服务 | AI、录像、后台 | mycard WindBot 由 srvpro 启动，srvpro 存储 YRP 文件并提供 HTTP 管理接口。可按上游配置外接 MySQL |

旧方案的 Docker 与原生依赖不同，TTT-MIX 在部署时取分支头。本项目的两个入口都执行 [native/build.sh](../native/build.sh)，使用一个版本锁、同一份源码和同一套验证。原生进程直接运行决斗，不依赖 Angelus、HTTP 决斗代理、WASM 或单独的 PostgreSQL 实例。

## 每房开关和 YRP

1. `Room` 仍用完整名称查找。srvpro 先执行原有模式解析，再调用 `extra_mode_list`。在监听前注册的函数只看上游传入的大写规则串，取第一个井号之前的部分，按 `,` 或 `，` 切分并精确匹配 `FTD`。结果存在房间对象，客户端的 `HostInfo` 布局保持原样。
2. `global.rawSpawn.call(this, param)` 给每个进程一份环境副本，显式写入 `SRVPRO_ROOM_FTD=1` 或 `0`。父进程环境保持不变，也没有整服开关。原生程序从第 13 个参数起接收用于恢复对局的种子，这些位置全部保留。每个 ygopro 进程只监听回环地址。
3. 在监听前为比赛各小局准备独立种子，普通房开关 02，FTD 房 03。恢复参数必须是有效的 32 字节 v1 种子，按原字节使用，后续新局沿用最后恢复的房规。出错拒绝启动。单打、双打及比赛先写录像头，再用八个字附加 1 洗牌，内核使用同样的八个字。禁洗沿用上游路径。
4. [规则锁](../rules408.lock) 定义 20 字节随机量、版本、开关和 10 字节公开校验。校验为 SHA-256(ASCII 前缀 + 前 22 字节) 的前 10 字节，八个字按小端传递。校验不具备鉴权作用。客户端遇到无标记按原规则处理，校验通过但版本或开关未知则停止。生产切换前归档旧录像与完整旧环境。
5. MR5 普通和首抽都是 0x50000，双打另加 0x20，禁洗另加 0x10。内核按局解码，首抽只解除 MR3 以后首回合的限制，保留 DR0 等规则。区域限制在开局时给场地注册一次 EFFECT_DISABLE_FIELD，掩码 0x00600060。见[测试客户端](clients.md)。

## 资源和版本

[native/upstream.py](../native/upstream.py) 校验 [upstream.lock](../upstream.lock) 的七个完整提交号。`YGOPRO` 来自 mycard/ygopro 的 `server`，`CORE` 和 `SCRIPT` 必须等于该树中 `ocgcore`、`script` 的 gitlink，仓库 URL 也必须与 `.gitmodules` 相符。直接检出这两个子仓库的指定提交，避免上游 HEAD 漂移。srvpro、WindBot 和 TTT-MIX 分别锁定。构建直接从各组件的 GitHub 上游获取锁定的提交。更新检查只查询 GitHub。若镜像落后或历史分叉，保留原锁定版本。候选提交只有能取回并通过验收才会提交 PR。

运行目录的资源布局如下。基础部分直接复制锁定版本，扩展部分单独安装，脚本使用散文件。

```text
srvpro/
├── ygopro/
│   ├── ygopro
│   ├── check-core
│   ├── cards.cdb                  mycard/ygopro-database 中文卡库
│   ├── lflist.conf                mycard 原表
│   ├── script/                    mycard/ygopro-scripts
│   └── expansions/
│       ├── script/                TTT-MIX/script 下的卡片脚本
│       └── lflist.conf            TTT-MIX/lflist.conf 原文件
└── windbot/
    ├── WindBot.exe
    ├── cards.cdb                  同一官方全卡库
    └── 408.json                   默认使用上游 Chaos408 牌组
```

`DataManager::ScriptReaderEx` 在基础脚本之前查找 `expansions/script/`。`DeckManager::LoadLFList` 和 srvpro 的 `loadLFList` 都先读扩展表，再读基础表。没有覆盖原始资源、拼接表文件或安装额外 CDB。原表顺序会随上游提交改变，`LF4` 指第一张原表。WindBot 使用 [windbot.patch](../patches/windbot.patch) 将其 HTTP 服务限制在本机，`AI` 的默认抽选限定为 Chaos408，保留上游完整 `bots.json` 供修改配置时使用。

FTD 与 2Pick 各自包含同版 [CMake 引擎配置](../native/engine.cmake)、[兼容性检查](../native/deps.sh)及[编译脚本](../native/engine.sh)。独立检出任一仓库即可构建。源文件范围与上游无 ZIP 服务端一致，Linux x86-64 保持 SSE2 基线。FTD 的顶层 [CMakeLists.txt](../CMakeLists.txt) 额外定义无界面回放工具 `check-core`。

[原生依赖模式](operations.md#原生依赖模式)决定 Node.js 与 npm、Lua、liblzma、SQLite 和 libevent 的来源。默认先编译并运行探针，系统库不合要求时按组件回退。服务端与 `check-core` 共用同一份引擎和 liblzma。默认部署要求构建录像检查工具，直接运行 CMake 时则保留旧系统库不支持 `LZMA1EXT` 时跳过工具的开发路径。Ubuntu 22.04 的 CI 分别检查自动回退与手工构建。

Docker 固定 Debian 镜像摘要并选择 `bundled`。归档核对 SHA-256。两服共用 [srvpro 依赖补丁](../native/srvpro-deps.patch)，只修改上游 `package-lock.json`，在其声明范围内更新 ws、underscore、moment、jszip 及部分间接依赖。构建和生产均用同一份锁执行 `npm ci`。升级 srvpro 如遇补丁冲突，请对照新上游锁重新生成差异并同步两仓，复测构建、收包、入房及录像。APT 包未锁定历史快照，精确回退时请保留镜像或完整发布目录。

## 卡库先于脚本更新时的处理

服务端仓库随附的 `cards.cdb` 只用来识别原有卡号。若独立中文库缺少原有卡号，构建会要求复核。对独立库新增的效果卡，构建先在基础与扩展脚本中查找对应文件。衍生物、无需效果脚本的通常怪兽和需要解析异画关系的卡仍由原内核规则处理。

新增效果卡缺少脚本时，只有三张 TTT-MIX 表均明确禁止且 Chaos408 卡组未使用，才允许继续构建。[资源检查](../native/resources.py) 保留完整卡库和禁限表，将待补脚本的卡号写入构建目录的 `gframe/pending_cards.inc`。[服务端读库补丁](../patches/ygopro.patch) 和无界面检查器使用同一份编译清单，跳过这些卡，其他禁限表或无禁限房也不能使用。原有卡的缺失脚本仍会触发全库检查。脚本到位后，下一次构建自动重新纳入校验。相应禁限仍按房间配置执行。

## 自动跟进上游

[更新工作流](../.github/workflows/update.yml) 在默认分支每六小时检查一次，也可手动触发。仓库需启用 Actions，允许 `GITHUB_TOKEN` 写入内容、创建和管理 PR。若组织禁止机器人开 PR，需要由仓库管理员调整 Actions 权限。工作流不会自动合并或切换生产服务。

- 读取全部上游分支。核心和脚本的独立分支若领先，仅记录差异，等 `server` 更新相应 gitlink 再一起升级。独立的 `DATABASE` 从 [mycard/ygopro-database](https://github.com/mycard/ygopro-database) 的 `master` 跟进 `locales/zh-CN/cards.cdb`，该文件内容不变时保留旧锁。构建只取锁定提交的这一份文件，服务端与 WindBot 使用同一份原始数据库。
- 检查 server 指向的新内核和脚本是否为原锁的后继，拒绝回退或分叉。TTT-MIX 只比较 `TTT-MIX/script` 目录树和 `TTT-MIX/lflist.conf`，单独改说明文件会跳过。上游卡库变化时报告新增且未列入第一张禁限表的卡号，合并前由维护者复核。
- 只有锁发生变化时才构建候选版。候选同时运行 Compose 和 Debian 12 原生检查，构建时比对上游 Premake 与本地 CMake 的源文件清单。只读作业重新取源码、应用补丁、编译、执行上游回归和完整 TCP 验收。任一失败均停止，旧 PR 保留。
- 发布作业重新检出本仓库，只接收并验证候选锁。PR 以默认分支为基准汇总所有待合并版本，提交可审阅的锁差异。上游源码及生成的 JS 在构建时还原，仓库只维护补丁。上游冲突需要人工调整补丁，工作流不会猜测冲突解法。
- 新 PR 创建成功后，才关闭同仓库、同目标分支、由 `github-actions[bot]` 创建且带指定分支前缀和标记的旧 PR。相同基线和候选锁复用同一 PR。分支在验证期间发生变化会停止发布，防止提出过期版本。人工 PR 保留。

[集成工作流](../.github/workflows/integration.yml) 单独检查 Compose、Debian 12、Ubuntu 22.04 和 Ubuntu 24.04 源码路径。Debian 12 原生部署另在 ARM64 主机验证。Compose 作业覆盖本地构建与隔离镜像仓库拉取。只有 `main` 推送且所有测试通过后，独立发布作业才将同一份已验收的 Linux amd64 镜像推到 GHCR，标签为完整提交 SHA 和 `main`。定时更新和 PR 不发布镜像。

[共用文件检查](../.github/workflows/shared.yml) 每周或手动比对 2Pick 主分支的依赖脚本、srvpro 依赖补丁、编解码探针和引擎构建文件。

```bash
python3 native/upstream.py --update
git diff -- upstream.lock
python3 tests/test_updates.py
bash deploy.sh && bash verify.sh
```

手动升级时特别检查下列事项。

1. 核对房间参数、种子布局、两种建局入口、官方选项透传、首抽与禁区。比较两服规则锁、共享头和测试向量。
2. 比较上游服务器构建清单和本项目 CMake，检查协议版本、Lua ABI 和客户端配套。对比官方卡库新卡号与 TTT-MIX 禁限表。禁限表按黑名单工作，新卡尚未列入时可能可用，审核者应等卡库和禁限表同步再合并。
3. [资源检查](../native/resources.py) 核对 SQLite、三段表顺序、表内卡号、扩展卡号和 AI 卡组。[原生检查](../tests/check-core.cpp) 跳过衍生物及无需效果脚本的卡，用上游异画规则查找脚本并逐张执行初始化，另取同名但内容不同的一份脚本确认扩展优先。初始化通过无法覆盖每张卡在所有局面的效果。
4. [TCP 验收](../tests/rooms.cjs) 取实际对局的 YRP2，调用无界面检查程序解压录像，按种子、选项和卡组顺序恢复，重放输入。投降局重放到最后一条输入后的待操作点，牌库耗尽局重放到 `MSG_WIN`。人工还应在目标图形客户端验证回放和时钟显示。

安装、并行试跑、备份和版本回退步骤见 [README](../README.md)。
