# ygopro-ftd

游戏王各端「先攻抽卡（FTD，First Turn Draw）」补丁方案与维护手册。

> **仓库定位（2026-12-02 起）**：本仓库是**文档与补丁归档**，不再承担构建。
> 各端的 FTD 编译已经迁到独立构建仓库的 `ftd` 分支（见下表），`master` 保持与上游一致。
> 本 README 是总入口；原理、三处补丁细节、服务端完整步骤请看主手册。

## 这是什么

FTD 补丁让游戏王对战各端支持「**先攻第一回合也抽卡**」（起手 6 张，而非标准 OCG 规则的 5 张）。本质是给 ocgcore 引擎加一个 `0x200` 选项位，并让服务端 / 客户端各端识别。

## 文件说明

| 文件 | 说明 | 状态 |
|---|---|---|
| `FTD先攻抽卡-全端修改与维护手册.md` | **主手册**（原理、三处补丁、服务端步骤、附录 A–F） | 现行 |
| `ocgcore-ftd-0x200.patch` | ocgcore 通用三处补丁（所有端共用） | 现行，与 `ftd` 分支内的 patch step 等价 |
| `srvpro2-ftd-0x200.patch` | srvpro2 的 `calculate-duel-options.ts` 补丁 | 现行（4080 服在用） |
| `srvpro-ocgcore-ftd-0x200.patch` | srvpro 的 ocgcore 三处补丁 | 有方案，未实测 |
| `srvpro-ygopro-ftd-0x200.patch` | srvpro 的 ygopro 主程序补丁 | 有方案，未实测 |
| `ygopro-build.yml` | 2026-10-17 生成的旧版完整 build.yml | **历史文件，已退役**：已被 `Abosulte/ygopro` 的 `ftd` 分支 `build-ftd.yml` 取代，仅作参考，勿直接拿去构建 |

主手册中引用的《[FTD]客户端在线编译教程.md》等配套文档在本机项目文档中心（`项目文档/`），不在本仓库。

## 现行构建仓库（2026-12-02 起）

统一结构：`master` = 干净对齐上游；`ftd` = master + FTD 三处补丁，默认分支，`push ftd` 自动出包。

| 用途 | 仓库 | master 来源 | FTD 产物 | 本地落地 |
|---|---|---|---|---|
| ygopro 客户端（Fluorohydride 系） | [Abosulte/ygopro](https://github.com/Abosulte/ygopro) | 对齐 `Fluorohydride/ygopro` | `YGOPro-<matrix.name>`（常用 `YGOPro-windows-x64-no-simd`） | `YGOPro-先攻抽卡.exe`，**原版 `YGOPro.exe` 不动** |
| ocgcore / ygopro2 内核（Fluorohydride 系） | [Abosulte/ygopro-core](https://github.com/Abosulte/ygopro-core) | 对齐 `Fluorohydride/ygopro-core` | `ocgcore-windows`（x64，21 导出） | `ocgcore.dll.Fluorohydride先攻抽卡-YYYYMMDD` |
| MDPro3 内核（nanahira 系） | [Abosulte/ygopro-core-nanahira](https://github.com/Abosulte/ygopro-core-nanahira) | 对齐 `purerosefallen/ygopro-core`，`sync-master.yml` 每日自动同步 | `ocgcore-windows-ftd`（35 导出） | `ocgcore.dll.nanahira先攻抽卡-YYYYMMDD` |
| srvpro2 服务器（4080 端口） | 服务端源码本地维护，不走 GitHub Actions | — | `srvpro2-ftd-0x200.patch` + 自建 wasm | wasm 必须 Docker 内 emscripten 3.1.6 编译 |

**内核路线不可混用**：MDPro3 必须用 nanahira 系（35 导出，含 14 个私有扩展），ygopro2 必须用 Fluorohydride 系（21 导出）。

## 上游更新后的维护流程

1. 更新 `master`：真 fork 点 Sync fork；nanahira 仓库由 `sync-master.yml` 每日北京时间 04:00 自动同步（也可 workflow_dispatch 手动触发）。
2. 合入 `ftd`：`git checkout ftd && git merge origin/master && git push`。三处补丁所在行上游长期未动，通常零冲突。
3. push 触发 `build-ftd.yml`，下载 artifact；确认日志里有 `FTD patch applied OK`。
4. 按上面的命名约定落地本地客户端。MDPro3 用 `switch_core.py` 切换内核，并用 `verify-build.cmd -Path <目录>` 验收（退出码 0 才算完成）。

## 各端支持状态

| 端 | 状态 |
|---|---|
| srvpro2 服务器（4080） | ✅ 已测试可用 |
| ygopro 客户端 | ✅ 2026-12-02 重新构建，`YGOPro-先攻抽卡.exe` 与原版共存 |
| ygopro2 内核（Fluorohydride，21 导出） | ✅ 2026-12-02 重新构建 |
| MDPro3 内核（nanahira，35 导出） | ✅ 2026-12-02 重新构建 |
| srvpro 服务器 | ⚠️ 有方案，**未测试** |
| 安卓版（YGOMobile / MDPro3 安卓） | ⚠️ 有方案，**未测试** |

## 关键提醒

- **服务端和客户端的 ocgcore 必须打同一份补丁**，否则录像重放对不上（客户端报错/数据错乱）。
- **两个服务端的环境变量不同**：srvpro2 用 `FIRST_TURN_DRAW=1`，srvpro 用 `YGO_FIRST_TURN_DRAW=1`（多了 `YGO_` 前缀）。
- **srvpro2 的 wasm 必须用 Docker 编译，锁定 emscripten 3.1.6**（Debian bookworm 仓库版）。本机直接编译（emscripten 版本不对）会导致 ABI 不匹配、对局初始化崩溃，**这是最容易踩的坑**。具体 Dockerfile 见主手册第三章 3.2 节。
- **MDPro3 只走 nanahira 内核，ygopro2 只走 Fluorohydride 内核**；导出表数量（35 / 21）是硬判据。
- **ygopro 客户端产物绝不覆盖 `YGOPro.exe`**，统一叫 `YGOPro-先攻抽卡.exe`。
- **已知风险**：nanahira 系掷币走 `gen_bits`（N 枚只抽 1 个随机数），若服务端是官方内核，含 ≥2 枚掷币的录像可能在第 366 个响应处 `MSG_RETRY`。使用者已确认接受此路线。

## 退役仓库

- `Abosulte/ygopro-core-koishi`：已被 `Abosulte/ygopro-core-nanahira` 取代，本机 token 无 `delete_repo` 权限，需在 GitHub 网页手动删除；完整备份在本机 `_work\backup-koishi-repo-20261202\`。

## 说明

本仓库内容由 AI 协助生成。srvpro2 与 Windows 三端（ygopro / ygopro2 / MDPro3）已经过实测；其余端为源码核验后的方案、待实测。
