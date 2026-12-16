# FTD 补丁使用指南

仅供 develop 新录像测试。在对应仓库的 Actions 选择分支 `test/yrp2-408` 的成功运行，从 Artifacts 下载。不要与正式 Release 混装。

| 构建入口 | 测试产物 | 适用范围 |
| --- | --- | --- |
| [经典 YGOPro](https://github.com/Abosulte/ygopro/actions) | YGOPro-windows-* | 重新链接的 EXE |
| [mycard](https://github.com/Abosulte/ygopro-core/actions) | mycard-yrp2-windows / mycard-yrp2-linux | 优先用与录制端一致的内核 |
| [nanahira](https://github.com/Abosulte/ygopro-core-nanahira/actions) | nanahira-yrp2-windows | 仅适用于 ABI 匹配的 x64 宿主，随机效果和调用次序需另测 |

## 安装补丁

- **经典 YGOPro**。解压对应架构的 Windows 产物，将 `YGOPro.exe` 重命名为 `YGOPro-先攻抽卡.exe`，放入现有客户端根目录，双击即可启动。原有的 `YGOPro.exe` 可以继续保留。
- **YGOPro2 或 MDPro3**。从上表两个独立核心项目中选择与当前客户端内核、ABI 和位数匹配的 `ocgcore.dll`。先关闭客户端并备份原 DLL，再用下载的 DLL 替换下表中的文件。若客户端无法启动，可恢复原 DLL。

| 客户端 | 要替换的文件 |
| --- | --- |
| YGOPro2 | `YGOPro2\YGOPro2_Data\Plugins\ocgcore.dll` |
| MDPro3 | `MDPro3\MDPro3_Data\Plugins\x86_64\ocgcore.dll` |

## 播放合服录像

经典客户端把录像放在 replay/。宿主必须把原始八个种子字传给 create_duel_v2，并原样传递官方选项。用干净副本测试，不需要额外禁区脚本或旧的 YPK。4088 仍需匹配 cards.cdb、基础脚本和 TTT-MIX 扩展，4082 按轮抽仓库配置卡库和旧效果脚本，切勿安装服务器的轮抽脚本。

先依次重放新 FTD、外服普通、新轮抽录像，核对起手、首抽、两个额外区和随机效果。再验证普通人机、残局和 YRP1。不能仅凭能打开文件判断兼容。旧 408 录像缺少标记，可能静默算错，请保留旧程序、DLL、脚本与卡库的独立副本。
