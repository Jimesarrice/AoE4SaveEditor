# 帝国时代 IV 存档修改器

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)

图形化的 AoE4 `datastore` 编辑器：自动找到你的存档，把所有解析出来的字段列成表，
双击就能改，保存时自动同步到**三份副本**并留备份。每个字段都有中文解释。

```
git clone / 解压后直接运行：
    python run.py
```

![界面截图](docs/screenshot.png)

---

## 1. 功能

- **自动识别存档位置**：扫描 `Documents\My Games\Age of Empires IV\Users\<SteamID64>\datastore`
  （含 OneDrive 文档目录），列出所有用户，默认选中**最近玩过**的那个，可随时切换。
- **自动识别 Steam 云端目录**：从注册表/常见路径找到 Steam，按
  `SteamID64 − 76561197960265728` 推出账号 ID，定位 `userdata\<账号>\1466860\remote`。
- **全部字段可视化编辑**：树形展示，容器可展开；叶子双击即可在下方输入新值；
  支持新增子项 / 删除所选（会触发完整重写）。
- **每个字段都有详细解释**：选中即显示说明、取值建议、所属文件路径；
  菜单「帮助 → 字段说明总表」可看汇总版。
- **一次保存，三份同步**：
  1. `datastore\<文件>`（游戏读取的那份）
  2. `datastore\cloud\<文件>`（Steam 云本地镜像）
  3. `Steam\userdata\<账号>\1466860\remote\<文件>`
  保存前弹出改动清单+目标路径确认，保存时自动备份，保存后重新解密回读校验。
- **安全机制**：
  - 写入前对内存里的新文件做“重新解析比对整棵树”校验，不一致就中止；
  - 原文件按时间戳备份到 `backups\<时间>\`；
  - 检测到 `RelicCardinal.exe` 正在运行时会提示先退出游戏（否则退出时会被游戏覆盖）。
- **快捷修改**：炼狱模式 `favor` / `favor_cap`、所有天赋满级、战役全解锁、教学提示次数归零。

## 2. 环境要求

- Windows + Python 3.8+
- tkinter（python.org 官方安装包自带；若缺失：`pip install tk` 或重装 Python 勾选 tcl/tk）
- AES 实现二选一：`pycryptodome` **或** `cryptography`（任一即可）

```
pip install pycryptodome
```

## 3. 使用步骤

1. **退出游戏**（重要：游戏运行时它会在退出时用内存数据覆盖存档）。
2. 运行 `python run.py`，程序自动检测存档；识别不到就点「浏览…」选择
   `...\My Games\Age of Empires IV\Users`。
3. 左侧选文件，右侧展开字段树，选中一个叶子字段 → 下方输入新值 → 「应用修改」。
4. 改完点右上「保存到全部副本」，确认弹窗里显示的改动清单与写入路径。
5. 进游戏确认。若数值又变回旧值，说明 Steam 云在启动阶段回拉了旧档：
   临时关掉 AoE4 的云同步再改一次，或确认三处副本都已写入（日志会逐条打印）。

## 4. 目录结构

```
AoE4SaveEditor/
├── run.py                     启动入口（--selftest 跑自检）
├── run.bat                    Windows 双击启动
├── requirements.txt           AES 依赖（pycryptodome 或 cryptography）
├── aoe4save/
│   ├── cityhash.py            CityHash64（密钥派生用）
│   ├── crypto.py              AES-256-CBC + EVP_BytesToKey + PKCS#7
│   ├── chunkformat.py         分块流读写、.rlt 文本读写（核心格式实现）
│   ├── store.py               单文件：加载 / 差异 / 最小改动或完整重写 / 校验
│   ├── locate.py              存档目录、多用户、Steam 云端目录定位
│   ├── fields.py              字段元数据（名称 / 解释 / 建议）
│   ├── datafiles.py           六个存档文件的清单与说明
│   ├── sync.py                三份副本的备份与原子写入
│   └── gui.py                 tkinter 界面
├── tools/
│   ├── gen_field_docs.py      由字段元数据生成 docs/FIELDS.md
│   └── make_screenshot.py     用假 SteamID 的临时副本生成演示截图（不碰真实存档）
├── docs/
│   ├── FORMAT.md              文件格式与加密算法
│   ├── FIELDS.md              字段说明总表（自动生成）
│   └── screenshot.png         界面截图
├── tests/
│   ├── format_roundtrip.py    重建未修改文件 → 与原文件逐字节比对
│   ├── selftest.py            端到端自检（不写盘）
│   ├── save_dryrun.py         在临时副本上跑完整保存流程
│   └── gui_smoke.py           界面冒烟测试
├── requirements.txt
├── LICENSE                    MITNC-1.0
└── backups/                   每次保存的自动备份（运行后生成，已 gitignore）
```

## 5. 支持的字段（摘要）

| 文件 | 主要字段 |
| --- | --- |
| `rogue_mode.rlc` | `favor`、`favor_pool_conqueror.favor/favor_cap`、`perks.*.level/durability`、`completedChallenges.*.perkpoint`、`talentPoints.*.points`、`veto`、`vetoChallenges`、`completedDifficulty`、`dailybonustime`、`header.*` |
| `campaign_progress.rlt` | `mission_unlocks.*`、`mission_rewards.*`、`setup`、`next_mission_to_unlock`、`subcampaign_unlocks.*`、`mission_complete_timestamps` |
| `campaign.rlt` | `subcampaign_seens.*`、`selected_subcampaign`、`version`、`loaded`、`created` |
| `coat_of_arms.rlt` | `Outline_Colour`、`Sigil_Frame_Colour`、`Frame_Colour`、`Pattern_Colour`、`Sigil_Colour`、`save_time` |
| `TrainingData.rld` | 每个教学提示的 `timesMet` |
| `flow.rlt` | `postGameState`、`matchStatsRequested`、`spectatorMode`、`leavingMatch`、`requestLeaveMatch` |

完整说明见 [`docs/FIELDS.md`](docs/FIELDS.md)，格式与算法见 [`docs/FORMAT.md`](docs/FORMAT.md)。

## 6. 自检

```
python run.py --selftest          # 检测目录 + 加载 + 改值 + 回读校验（不写盘）
python tests/format_roundtrip.py  # 未修改文件重建后与原文件逐字节比对
python tests/gui_smoke.py         # 界面冒烟测试
```

`format_roundtrip` 是本工具可信度的核心证据：对未修改的存档，
**重建出来的字节与原文件完全相同**（`.rlc` 需正确 SteamID64 才能解密比对）。

## 7. 原理速览

- `.rlc` = AES-256-CBC，密钥 = `CityHash64(SteamID64)` + 23 字节固定尾巴，经
  `EVP_BytesToKey(SHA1, salt=72140000c9280000, count=4)` 派生 key/iv。
- `.rld` / `.rlc` 明文 = “tag + 负载”的分块流，表体按层序写出、靠 id 回填嵌套。
- `.rlt` = 纯文本 Lua 表，CRLF + Tab，浮点 5 位小数。

## 8. 免责声明

仅供单机/离线修改自己的存档。修改存档可能影响成就、云同步或联机体验，
请先备份（工具会自动备份到 `backups/`）。改动前建议关闭 Steam 云同步。

本项目与 Microsoft / Relic Entertainment / World's Edge 无关，
Age of Empires 为微软的注册商标。所有格式结论均来自对**自己本机存档**的静态分析。

## 9. 许可证

[MIT + NO CLAUDE License (MITNC-1.0)](LICENSE) © 2026 Jimes (GitHub @Jimesarrice)

欢迎 issue / PR。
