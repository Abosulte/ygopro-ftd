# FTD 补丁使用指南

在线打牌由服务器执行规则。客户端需要兼容协议 `0x1362`。本合服的 YRP2 用 `0x200` 表示先攻首抽，用 `0x400` 表示禁用额外怪兽区。回放时内核会重算决斗，需要匹配版本的卡库和脚本。

| 下载入口 | 选择的产物 | 适用范围 |
| --- | --- | --- |
| [经典 YGOPro 构建](https://github.com/Abosulte/ygopro/actions) | 对应架构的 `YGOPro-windows-*` 和同次运行的 `ftd-replay-rule` | 自带配套 mycard 内核。配齐合服卡库和卡片脚本后可回放 `0x200`、`0x400` 录像。 |
| [mycard 独立核心构建](https://github.com/Abosulte/ygopro-core/actions) | `ocgcore-windows` 的 x86/x64 DLL，或 `ocgcore-linux` 的 x64 SO，以及 `ftd-replay-rule` | 适用于能动态加载相同 ABI 内核的客户端。核心跟随本合服版本锁；宿主需传入完整录像选项并提供配套资源。 |
| [nanahira 独立核心构建](https://github.com/Abosulte/ygopro-core-nanahira/actions) | Windows x64 `ocgcore-windows-ftd` 和 `ftd-replay-rule` | 适用于 ABI 匹配的 nanahira 客户端。支持这两个选项位，跨内核精确重放 mycard 录像未经验证。 |

在 GitHub 登录后，到运行页底部的 **Artifacts** 下载。需要后续版本时，从各仓库的 Actions 选择 **ftd** 分支最近一次成功且有产物的构建。

## 安装补丁

- **经典 YGOPro**。解压对应架构的 Windows 产物，将 `YGOPro.exe` 重命名为 `YGOPro-先攻抽卡.exe`，放入现有客户端根目录，双击即可启动。原有的 `YGOPro.exe` 可以继续保留。
- **YGOPro2 或 MDPro3**。从上表两个独立核心项目中选择与当前客户端内核、ABI 和位数匹配的 `ocgcore.dll`。先关闭客户端并备份原 DLL，再用下载的 DLL 替换下表中的文件。若客户端无法启动，可恢复原 DLL。

| 客户端 | 要替换的文件 |
| --- | --- |
| YGOPro2 | `YGOPro2\YGOPro2_Data\Plugins\ocgcore.dll` |
| MDPro3 | `MDPro3\MDPro3_Data\Plugins\x86_64\ocgcore.dll` |

## 播放合服录像

带 `0x400` 的录像需要加载 `special.lua`。从补丁同一次构建的 `ftd-replay-rule` 产物中解出该脚本，按下表安装。各路径均相对于对应客户端的 `.exe` 所在目录。

| 客户端 | `special.lua` 安装位置 |
| --- | --- |
| 经典 YGOPro | `expansions\script\special.lua`。在 `system.conf` 中设定 `prefer_expansion_script = 1`。 |
| YGOPro2 | `expansions\script\special.lua`。`expansions` 与 `YGOPro2_Data` 同级。 |
| MDPro3 | 将脚本打包为 `Expansions\MDPro3-FTD-Replay-Rule.ypk`，包内路径为 `expansions/script/special.lua`。回放读取器从已挂载的压缩包查找该脚本，单独放置散文件不会被读取。 |

MDPro3 的 `.ypk` 制作方法：在临时目录中创建 `expansions\script\` 并放入 `special.lua`，用 ZIP 格式压缩整个 `expansions` 文件夹，再将压缩包改名为 `MDPro3-FTD-Replay-Rule.ypk`。打开压缩包确认顶层是小写的 `expansions`，且 `special.lua` 位于它下面的 `script` 中。将 `.ypk` 放进 `MDPro3.exe` 同级的 `Expansions\`，然后重启客户端。可与已有的 `TTT-MIX.ypk` 并存。

回放还需要与录像配套的 `cards.cdb`、基础脚本和 TTT-MIX 扩展脚本，可从合服部署的资源目录取得。经典 YGOPro 将录像放入 `replay/`。独立内核要求宿主把完整的录像选项传给 `start_duel`。没有 `0x400` 的历史录像按原规则回放，请使用该录像配套的内核和资源。

三个项目每六小时检查更新。经典客户端跟随 Fluorohydride 客户端及合服资源，mycard 独立核心跟随合服的版本锁和补丁，nanahira 独立核心从 GitHub 镜像检查更新。nanahira 切换镜像时确认其包含锁定提交 `db8450d`，且同步只接受当前基线的后继提交。 [nanahira GitHub 镜像](https://github.com/purerosefallen/ygopro-core/tree/master)

[返回部署说明](../README.md)
