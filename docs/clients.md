# FTD 补丁使用指南

在线打牌由服务器执行规则。客户端需要兼容协议 `0x1362`。本合服的 YRP2 用 `0x8000` 表示先攻首抽，用 `0x4000` 表示禁用额外怪兽区。回放时内核会重算决斗，需要匹配版本的卡库和脚本。

**先确认录制版本。** 升级前的 408 录像使用 `0x200` 和 `0x400`。新版不把这两个位解释为 408 房规，请用录制时的旧版补丁和资源回放。可单独保留 [经典版](https://github.com/Abosulte/ygopro/releases/tag/ftd-e2b0f5c0313a)、[mycard](https://github.com/Abosulte/ygopro-core/releases/tag/ftd-025713c7e5a1) 或 [nanahira](https://github.com/Abosulte/ygopro-core-nanahira/releases/tag/ftd-5f5e32197cfa) 的升级前版本。

| 下载入口 | 选择的产物 | 适用范围 |
| --- | --- | --- |
| [经典 YGOPro](https://github.com/Abosulte/ygopro/releases) | 按架构选择 `YGOPro-windows-*.zip`，并下载 `ftd-replay-rule.zip` | 自带配套 mycard 内核。配齐合服卡库和卡片脚本后可回放 `0x8000`、`0x4000` 录像。 |
| [mycard 独立内核](https://github.com/Abosulte/ygopro-core/releases) | `ocgcore-windows-ftd.zip`（x86、x64 DLL）和 `ftd-replay-rule.zip` | 核心跟随合服版本锁。宿主需要兼容内核 ABI，传入完整录像选项并提供配套资源。 |
| [nanahira 独立内核](https://github.com/Abosulte/ygopro-core-nanahira/releases) | `ocgcore-windows-ftd.zip`（x64 DLL）和 `ftd-replay-rule.zip` | 适用于 ABI 匹配的 nanahira 客户端。支持这两个选项位，跨内核精确重放 mycard 录像未经验证。 |

打开对应的 Releases 页面，在同一版本的 **Assets** 中下载程序或内核和回放规则包。两个独立内核的压缩包同名，请按客户端选择仓库。

如需 mycard 的 Linux x64 动态库，请登录 GitHub，打开该版本发布说明中的**构建记录**，在 **Artifacts** 下载 `ocgcore-linux-ftd`。

## 安装补丁

- **经典 YGOPro**。解压对应架构的 Windows 产物，将 `YGOPro.exe` 重命名为 `YGOPro-先攻抽卡.exe`，放入现有客户端根目录，双击即可启动。原有的 `YGOPro.exe` 可以继续保留。
- **YGOPro2 或 MDPro3**。从上表两个独立核心项目中选择与当前客户端内核、ABI 和位数匹配的 `ocgcore.dll`。先关闭客户端并备份原 DLL，再用下载的 DLL 替换下表中的文件。若客户端无法启动，可恢复原 DLL。

| 客户端 | 要替换的文件 |
| --- | --- |
| YGOPro2 | `YGOPro2\YGOPro2_Data\Plugins\ocgcore.dll` |
| MDPro3 | `MDPro3\MDPro3_Data\Plugins\x86_64\ocgcore.dll` |

## 播放合服录像

带 `0x4000` 的录像需要加载 `special.lua`。从补丁同一次构建的 `ftd-replay-rule` 产物中解出该脚本，按下表安装。各路径均相对于对应客户端的 `.exe` 所在目录。

| 客户端 | `special.lua` 安装位置 |
| --- | --- |
| 经典 YGOPro | `expansions\script\special.lua` |
| YGOPro2 | `expansions\script\special.lua`|
| MDPro3 | 将脚本打包为 `Expansions\MDPro3-FTD-Replay-Rule.ypk`，包内路径为 `expansions/script/special.lua`。回放读取器从已挂载的压缩包查找该脚本，单独放置散文件不会被读取。 |

MDPro3 的 `.ypk` 制作方法：在临时目录中创建 `expansions\script\` 并放入 `special.lua`，用 ZIP 格式压缩整个 `expansions` 文件夹，再将压缩包改名为 `MDPro3-FTD-Replay-Rule.ypk`。打开压缩包确认顶层是小写的 `expansions`，且 `special.lua` 位于它下面的 `script` 中。将 `.ypk` 放进 `MDPro3.exe` 同级的 `Expansions\`，然后重启客户端。可与已有的 `TTT-MIX.ypk` 并存。

回放还需要与录像配套的 `cards.cdb`、基础脚本和 TTT-MIX 扩展脚本，可从合服部署的资源目录取得。经典 YGOPro 将录像放入 `replay/`。独立内核要求宿主把完整的录像选项传给 `start_duel`。

三个项目每六小时检查一次上游。有变化时创建或更新一个同步 PR，人工审核后用 **Create a merge commit** 合并到 `ftd`，保留原始提交历史。`master` 跟进已审核的上游原始提交，`ftd` 保留补丁。构建成功后自动发布，定时检查本身不出包。

经典客户端跟随 [Fluorohydride/ygopro](https://github.com/Fluorohydride/ygopro/tree/master)，并检查配套核心、回放补丁和脚本。mycard 内核跟随[合服版本锁](https://github.com/Abosulte/ygopro-ftd/blob/main/upstream.lock) 的 `CORE`，nanahira 内核跟随 [purerosefallen/ygopro-core](https://github.com/purerosefallen/ygopro-core/tree/master) 的 `master`。

[返回部署说明](../README.md)
