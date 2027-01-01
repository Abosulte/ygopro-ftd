# 实现和维护说明

## 从源项目提取的行为

研究基线为 [Abosulte/ygopro-ftd 的 01f32a9](https://github.com/Abosulte/ygopro-ftd/tree/01f32a9e6976e51e67150d4b4f764c3db7615d72)。该版本的 README、`upstream.lock`、`prepare.sh`、两套部署入口、Compose 配置和三个补丁共同确定了以下行为。

| 原有位置 | 负责的行为 | 本实现 |
| --- | --- | --- |
| srvpro2 房规、registry 和录像计算 | 解析一个房间的选项，开局和录像都带上它 | [srvpro.patch](../patches/srvpro.patch) 注册房规，在该房间的本地子进程设置开关 |
| Angelus Worker | 把开关变成决斗选项，和规则、双打、洗牌选项合并 | [ygopro.patch](../patches/ygopro.patch) 在原生单打及双打开局路径中合并，同一变量写 YRP 和启动内核 |
| nanahira WASM 内核 | 同时影响抽卡数查询和真正的规则抽卡 | [core.patch](../patches/core.patch) 将规则判断集中到 mycard 原生内核的 `get_draw_count` |
| WindBot、PostgreSQL 和管理服务 | AI、录像、后台 | mycard WindBot 由 srvpro 启动，srvpro 存储 YRP 文件并提供 HTTP 管理接口。可按上游配置外接 MySQL |

旧方案的 Docker 与原生依赖不同，TTT-MIX 在部署时取分支头。本项目的两个入口都执行 [native/build.sh](../native/build.sh)，使用一个版本锁、同一份源码和同一套验证。原生进程直接运行决斗，不依赖 Angelus、HTTP 决斗代理、WASM 或单独的 PostgreSQL 实例。

## 每房开关和 YRP

1. `Room` 仍用完整名称查找。srvpro 先执行原有模式解析，再调用 `extra_mode_list`。在监听前注册的函数只看上游传入的大写规则串，取第一个井号之前的部分，按 `,` 或 `，` 切分并精确匹配 `FTD`。结果存在房间对象，客户端的 `HostInfo` 布局保持原样。
2. `global.rawSpawn.call(this, param)` 给每个进程一份环境副本，显式写入 `SRVPRO_ROOM_FTD=1` 或 `0`。父进程环境保持不变，也没有整服开关。原生程序从第 13 个参数起接收用于恢复对局的种子，这些位置全部保留。每个 ygopro 进程只监听回环地址。
3. `SingleDuel::TPResult` 负责单局和比赛的每一小局，`TagDuel::TPResult` 负责双打。二者在 `last_replay.WriteInt32(opt, false)` 之前按需合并 `DUEL_FIRST_TURN_DRAW`，随后调用 `start_duel(pduel, opt)`。录像与实战不需要分别计算这个位。

| 规则 | 录像中的完整选项 |
| --- | --- |
| 普通大师规则 2020 | `0x00054000` |
| FTD 单打或比赛 | `0x0005C000` |
| FTD 双打 | `0x0005C020` |
| FTD 禁止洗牌 | `0x0005C010` |
| MR1 | `0x00014000` |

高 16 位为大师规则。低位 `0x10` 为禁止洗牌、`0x20` 为双打、`0x8000` 为 FTD、`0x4000` 为禁用额外怪兽区。内核仅在首回合、当前玩家、MR3 及以上且未开 FTD 时将规则抽卡数置零。回合处理直接使用该查询，继续执行既有的抽卡数效果、跳过抽卡阶段及正常抽卡事件。`DR0` 仍然抽 0 张，MR1 和 MR2 保留原规则。起手逻辑、重连状态和胜负结算没有额外加牌。

[上游核心 PR #870](https://github.com/Fluorohydride/ygopro-core/pull/870) 和 [客户端 PR #3186](https://github.com/Fluorohydride/ygopro/pull/3186) 为 TCG 非公开诱发效果引入 `0x200` 选项。408 暂用低 16 位的最高两位，不改变种子、录像格式或房间协议。升级前的 408 录像使用 `0x200` 和 `0x400`。新版不把这两个位解释为 408 房规，请用录制时的旧版补丁和资源回放。

**兼容边界**　使用 FTD 的客户端及其回放内核必须理解 `0x8000`。经典客户端的 `ReplayMode::StartDuel` 将录像的 `duel_flag` 传给本地内核。可将本项目的 `core.patch` 应用于锁定的 mycard 核心，为客户端重新构建相同版本的核心库，静态链接客户端还需重新链接主程序。客户端需使用相同卡库、脚本及扩展优先顺序。旧版 nanahira 录像仅凭同一位值不能保证跨内核精确复现。本仓库构建服务器和无界面回放检查程序，客户端可执行文件需另行构建。

单打、比赛和双打将 `0x4000` 传入 `start_duel`，由内核通过调用者的脚本读取器加载 `./expansions/script/special.lua`。脚本以 `EFFECT_DISABLE_FIELD` 注册 `0x600060`，屏蔽双方怪兽区序号 5 和 6。服务端为每小局的开局选项及 YRP2 写入 `0x4000`。[客户端回放补丁](../patches/client-replay.patch) 检查资源是否存在，回放核心负责加载。独立 DLL 或 SO 也能识别该位，前提是宿主保留完整决斗选项并可读此路径。未带该位的录像保持原流程。TCP 测试检查区域禁用消息，重放测试直接检查内核区域状态。

## 资源和版本

[native/upstream.py](../native/upstream.py) 校验 [upstream.lock](../upstream.lock) 的六个完整提交号。`YGOPRO` 来自 mycard/ygopro 的 `server`，`CORE` 和 `SCRIPT` 必须等于该树中 `ocgcore`、`script` 的 gitlink，仓库 URL 也必须与 `.gitmodules` 相符。直接检出这两个子仓库的指定提交，避免上游 HEAD 漂移。srvpro、WindBot 和 TTT-MIX 分别锁定。构建直接从各组件的 GitHub 上游获取锁定的提交。更新检查只查询 GitHub。若镜像落后或历史分叉，保留原锁定版本。候选提交只有能取回并通过验收才会提交 PR。

运行目录的资源布局如下。基础部分直接复制锁定版本，扩展部分单独安装，脚本使用散文件。

```text
srvpro/
├── ygopro/
│   ├── ygopro
│   ├── check-core
│   ├── cards.cdb                  mycard/ygopro 官方全卡库
│   ├── lflist.conf                mycard 原表
│   ├── script/                    mycard/ygopro-scripts
│   └── expansions/
│       ├── script/                TTT-MIX/script 下的卡片脚本
│       │   └── special.lua        本仓库的额外怪兽区规则
│       └── lflist.conf            TTT-MIX/lflist.conf 原文件
└── windbot/
    ├── WindBot.exe
    ├── cards.cdb                  同一官方全卡库
    └── 408.json                   默认使用上游 Chaos408 牌组
```

`DataManager::ScriptReaderEx` 在基础脚本之前查找 `expansions/script/`。`DeckManager::LoadLFList` 和 srvpro 的 `loadLFList` 都先读扩展表，再读基础表。没有覆盖原始资源、拼接表文件或安装额外 CDB。原表顺序会随上游提交改变，`LF4` 指第一张原表。旧版 WindBot 使用 [windbot.patch](../patches/windbot.patch) 将 HTTP 服务限制在本机。新版使用原生 `ServerAddress`，构建时检查默认配置和监听代码。`AI` 的默认抽选限定为 Chaos408，保留上游完整 `bots.json` 供修改配置时使用。

FTD 与 2Pick 各自包含同版 [CMake 引擎配置](../native/engine.cmake)、[兼容性检查](../native/deps.sh)及[编译脚本](../native/engine.sh)。独立检出任一仓库即可构建。源文件范围与上游无 ZIP 服务端一致，Linux x86-64 保持 SSE2 基线。FTD 的顶层 [CMakeLists.txt](../CMakeLists.txt) 额外定义无界面回放工具 `check-core`。

[原生依赖模式](operations.md#原生依赖模式)决定 Node.js 与 npm、Lua、liblzma、SQLite 和 libevent 的来源。默认先编译并运行探针，系统库不合要求时按组件回退。服务端与 `check-core` 共用同一份引擎和 liblzma。默认部署要求构建录像检查工具，直接运行 CMake 时则保留旧系统库不支持 `LZMA1EXT` 时跳过工具的开发路径。Ubuntu 22.04 的 CI 分别检查自动回退与手工构建。

Docker 固定 Debian 镜像摘要并选择 `bundled`。归档核对 SHA-256。两服共用 [srvpro 依赖补丁](../native/srvpro-deps.patch)，只修改上游 `package-lock.json`，在其声明范围内更新 ws、underscore、moment、jszip 及部分间接依赖。构建和生产均用同一份锁执行 `npm ci`。升级 srvpro 如遇补丁冲突，请对照新上游锁重新生成差异并同步两仓，复测构建、收包、入房及录像。APT 包未锁定历史快照，精确回退时请保留镜像或完整发布目录。

## 禁限表与服务端卡库的更新时间差

服务端与 WindBot 都原样使用 `YGOPRO` 锁定提交根目录的 `cards.cdb`。[资源检查](../native/resources.py) 将 TTT-MIX 的 `lflist.conf` 原样复制到 `ygopro/expansions/`。原生引擎对表内每条记录计算哈希，过滤卡号会改变结果。

- **表先更新**。卡库暂缺的合法卡号仍保留在表中，禁止、限制和准限制均适用。构建日志按卡号去重并显示总数和前 20 项。缺少卡片数据时不能用该卡。后续 `server` 提交补齐后，按当时选用的表执行，无需再等一次 TTT-MIX 变更。
- **库先更新**。第一张表未列出的新卡可能可用。更新任务用 `Review new cards outside the first TTT list` 提醒维护者复核。
- **其他校验**。仍检查数据库完整性、三段表的顺序和格式、有效卡号范围、每段禁卡、扩展脚本对应的卡号及 Chaos408 牌组。卡库已有卡片仍须通过内核脚本检查。

## 自动跟进上游

[更新工作流](../.github/workflows/update.yml) 每天北京时间 00:17 检查默认分支，也可手动触发。每次运行在 Actions 摘要中提供结果、候选差异（如有）和 PR 或失败步骤链接。仓库需启用 Actions，允许 `GITHUB_TOKEN` 写入内容、创建和管理 PR。若组织禁止机器人开 PR，需要由仓库管理员调整 Actions 权限。工作流不会自动合并或切换生产服务。

- 读取 srvpro、引擎、TTT-MIX 和 WindBot 分支。核心和脚本只跟随 `server` 的 gitlink，不单独查询其分支头。全卡库随该版本更新。
- 检查 server 指向的新内核和脚本是否为原锁的后继，拒绝回退或分叉。TTT-MIX 只比较 `TTT-MIX/script` 目录树和 `TTT-MIX/lflist.conf`，单独改说明文件会跳过。上游卡库变化时报告新增且未列入第一张禁限表的卡号，合并前由维护者复核。
- 只有锁发生变化时才构建候选版。候选同时运行 Compose 和 Debian 12 原生检查，构建时比对上游 Premake 与本地 CMake 的源文件清单。只读作业重新取源码、应用补丁、编译、执行上游回归和完整 TCP 验收。任一失败均停止，旧 PR 保留。
- srvpro 在通用补丁之外，按源码是否包含 `https-worker-thread.coffee` 选择 `srvpro-worker.patch` 或 `srvpro-legacy.patch`，两份一起校验和应用。部署包不含可选的 Rust spawn-helper。提供该程序时才运行依赖它的两项测试，其余服务端测试照常运行。
- 发布作业重新检出本仓库，只接收并验证候选锁。PR 以默认分支为基准汇总所有待合并版本，提交可审阅的锁差异。上游源码及生成的 JS 在构建时还原，仓库只维护补丁。上游冲突需要人工调整补丁，工作流不会猜测冲突解法。
- 自动更新固定使用 `bot/mycard`，请勿在此分支手工提交。相同基线和候选锁复用已有提交，开 PR 失败后可直接重试。新的候选通过验证后，机器人更新同一个待审 PR 和版本对照表。合并后可删除该分支，保留时下次会复用。
- 发布前核对默认分支、机器人提交和 PR 标记，推送时用 `--force-with-lease` 防止覆盖并发修改。若同名分支被人工 PR 占用则停止发布。发布成功后，才关闭同仓库、同目标分支且带标记的旧版 `automation/mycard-*` 机器人 PR。

[集成工作流](../.github/workflows/integration.yml) 单独检查 Compose、Debian 12、Ubuntu 22.04 和 Ubuntu 24.04 源码路径。Debian 12 原生部署另在 ARM64 主机验证。Compose 作业覆盖本地构建与隔离镜像仓库拉取。只有 `main` 推送且所有测试通过后，独立发布作业才将同一份已验收的 Linux amd64 镜像推到 GHCR，标签为完整提交 SHA 和 `main`。定时更新和 PR 不发布镜像。

[共用文件检查](../.github/workflows/shared.yml) 每周或手动比对 2Pick 主分支的依赖脚本、srvpro 依赖补丁、编解码探针和引擎构建文件。

```bash
python3 native/upstream.py --update
git diff -- upstream.lock
python3 tests/test_updates.py
bash deploy.sh && bash verify.sh
```

手动升级时特别检查下列事项。

1. `common.h` 的选项位是否仍可用，`get_draw_count`、`process_turn`、两处 `TPResult`、录像格式及 `rawSpawn` 签名是否变化。脚本会拒绝 gitlink 错配、补丁冲突和重复定义的 `0x8000` 和 `0x4000`。
2. 比较上游服务器构建清单和本项目 CMake，检查协议版本、Lua ABI 和客户端配套。对照上面的两种更新时间差，复核新入库且未列入默认表的卡号。
3. [资源检查](../native/resources.py) 核对 SQLite、三段表顺序、表内卡号、扩展卡号和 AI 卡组。[原生检查](../tests/check-core.cpp) 跳过衍生物及无需效果脚本的卡，用上游异画规则查找脚本并逐张执行初始化，另取同名但内容不同的一份脚本确认扩展优先。初始化通过无法覆盖每张卡在所有局面的效果。
4. [TCP 验收](../tests/rooms.cjs) 取实际对局的 YRP2，调用无界面检查程序解压录像，按种子、选项和卡组顺序恢复，重放输入。投降局重放到最后一条输入后的待操作点，牌库耗尽局重放到 `MSG_WIN`。人工还应在目标图形客户端验证回放和时钟显示。

安装、并行试跑、备份和版本回退步骤见 [README](../README.md)。
