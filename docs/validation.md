# 原生验收记录

2026-12-12 在 Windows x64 使用 MinGW、CMake Release、Node 24.22.3 和 .NET Framework 4.8 运行。本次 [upstream.lock](../upstream.lock) 的 SHA-256 为 `54c2de65a06d8c13cc3dbe84b61badfd1acb931347aae115e2360f4f2f98d5bc`。更新上游后请重新运行 [README 中的验证命令](../README.md#验证管理和录像)。

## 对局

本机通过 TCP 连接实际运行的 srvpro，使用原生 ygopro 子进程。固定示例密码和随机后缀各跑一轮，每轮共 15 种房间、17 小局，另验收 AI 准备。下表文件名对应这次随源码单独提供的样例录像包。测试角色都是自动化客户端。

| 房间 | 样例 YRP 文件名 | 实际结果 |
| --- | --- | --- |
| `111` | `01-normal.yrp` | 先攻主阶段手牌 5 张，重连及观战通过 |
| `FTD#111` | `02-ftd.yrp` | 先攻主阶段手牌 6 张，重连通过 |
| `FTD,M#111` | `03-match-1.yrp`、`03-match-2.yrp` | 比赛两小局各首抽 1 张 |
| `T,FTD#123` | `04-tag.yrp` | 四人双打首抽 1 张，录像同时保留双打和 FTD 位 |
| `MR1#111` | `05-mr1.yrp` | 未设置 FTD 位，规则首抽 1 张 |
| `FTD,DR35#111` | `12-deck-out.yrp` | 先攻首抽 35 张，下一次抽牌时牌库耗尽，后攻获胜 |

前五个房间同时存在，管理接口返回了各自完整的房名和模式。两次重连均恢复了正确的手牌数和逐字节相同的操作请求。还检查了中文逗号、小写、禁止洗牌、抽卡数 0、没有井号、仅在井号后写 FTD 和参数包含 FTD 子串的情况。Chaos408 机器人入房并准备成功。

每份服务器存档都与客户端收到的 YRP2 相同。无界面检查程序用同一内核重放了所有记录的操作，核对首回合手牌和选项。投降局以最后一次等待操作为终点，牌库耗尽局核对内核发出的胜者与胜因。可把上述样例放到匹配客户端的 `replay/` 目录人工复核。

## 卡库与扩展

逐一比对了上游的 13,721 个基础脚本目录文件、538 个扩展脚本目录文件和部署副本。内核读取 15,250 条卡片数据，完成 14,200 次脚本初始化，验证了同名卡片脚本优先读取扩展版本。检查了四个禁限表序号，对应禁卡会返回禁限表错误。卡号 6631034 在默认表被禁，在第三表可用。

| 运行目录中的文件 | SHA-256 |
| --- | --- |
| `ygopro/cards.cdb` | `549e2ba224b0e30cb177181d1f4da9aa84c874d21096352402a1e84d2ffdce19` |
| `ygopro/lflist.conf` | `3d393b93863a39cde7725a95b0859c5c315e103c378beec7c12bfadefc8f4989` |
| `ygopro/expansions/lflist.conf` | `65e8dbd55a69ecf80804526dad9866e8c54eb1ba0273f4a377b76fae0582ed26` |

## 本次 Windows 验收的范围

- 当时的本机环境没有 Docker Engine 或可用的 Linux 子系统。后续的 Compose、Debian 和 Ubuntu 验收可查阅 [集成工作流](https://github.com/Abosulte/ygopro-ftd/actions/workflows/integration.yml)。
- 上游五个 JS 测试文件中四个通过，`deck-delete.test.js` 在 Windows 创建符号链接时报 `EPERM`。Linux 构建保留了完整测试命令。
- 未使用图形客户端，也未连接外部 MySQL。当时在本地以离线测试覆盖版本校验及 PR 更新逻辑。
