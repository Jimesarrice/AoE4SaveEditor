# 帝国时代 IV datastore 字段说明

本文件由 `tools/gen_field_docs.py` 从 `aoe4save/fields.py` 的字段元数据自动生成，修改字段说明请改源码后重新生成。

## 一、文件一览

| 文件 | 内容 | 格式 | 云端副本 |
| --- | --- | --- | --- |
| `rogue_mode.rlc` | 炼狱模式进度 | RLC | datastore\cloud + Steam remote |
| `campaign_progress.rlt` | 战役进度 | RLT | datastore\cloud + Steam remote |
| `campaign.rlt` | 战役选择 | RLT | Steam remote |
| `coat_of_arms.rlt` | 纹章配色 | RLT | datastore\cloud + Steam remote |
| `TrainingData.rld` | 教学/训练数据 | RLD | 无 |
| `flow.rlt` | 界面流程状态 | RLT | 无 |

### `rogue_mode.rlc` —— 炼狱模式进度

Crucible/炼狱模式的存档：恩惠(favor)、已获天赋、已完成挑战、奖池、难度等。该文件是 AES-256-CBC 加密的分块流，密钥由你的 SteamID64 派生。

### `campaign_progress.rlt` —— 战役进度

战役任务的解锁/完成情况、奖励领取、下一个要解锁的任务、各子战役是否解锁。纯文本 Lua 表。

### `campaign.rlt` —— 战役选择

哪些子战役的过场/剧情已经看过、当前选中的子战役、版本号等。

### `coat_of_arms.rlt` —— 纹章配色

玩家纹章(coat of arms)的各个颜色槽位色号与保存时间。

### `TrainingData.rld` —— 教学/训练数据

每个教学提示(如 HighlightBarracksIcon)被触发过多少次(timesMet)。二进制分块流。

### `flow.rlt` —— 界面流程状态

主界面/对局流程的开关位：是否处于赛后、是否请求了比赛统计、是否观战、是否正在退出等。

## 二、字段明细

路径相对于文件的“逻辑根”，即外层 `LuaDataStore` 里面的那一层。

### `rogue_mode`

- 名称：**炼狱模式（Crucible）存档根**
- 说明：整个炼狱模式的进度表，下面每一项都可以单独修改。

### `rogue_mode / favor`

- 名称：**恩惠余额 favor**
- 说明：炼狱模式里可直接消费的“恩惠”货币余额。重掷/购买选项、部分天赋操作会消耗它；数值是游戏每次保存时原样写回的累计余额，与存档里其它字段没有可推导的公式关系。
- 取值：整数，0 起
- 建议：常用改法：改成 50000，进游戏即可消费。

### `rogue_mode / favor_pool_conqueror`

- 名称：**征服者难度奖池**
- 说明：按难度结算的恩惠奖池，含当前池值和池上限。

### `rogue_mode / favor_pool_conqueror / favor`

- 名称：**奖池当前值**
- 说明：征服者难度奖池里已累积的恩惠。
- 取值：整数

### `rogue_mode / favor_pool_conqueror / favor_cap`

- 名称：**奖池上限 favor_cap**
- 说明：该奖池可累积的最大值。只影响奖池，不会夹住顶层的 favor 余额。
- 取值：整数
- 建议：想让奖池继续涨，把它一起调大。

### `rogue_mode / dailybonustime`

- 名称：**每日奖励计时**
- 说明：每日奖励(首胜/每日加成)的计时字段。单位尚未完全确认（不是毫秒时间戳，换算成秒约 6 年，更像“某个自定义纪元下的秒数/分钟数”）。
- 取值：整数
- 建议：改动它可能重置每日奖励冷却；没有把握时建议不要动。

### `rogue_mode / completedDifficulty`

- 名称：**已通关最高难度**
- 说明：玩家在炼狱模式里通关过的最高难度等级（观察值为 7）。
- 取值：0–7 左右
- 建议：调大可能解锁高难度相关奖励；超过游戏定义的难度可能被忽略。

### `rogue_mode / header`

- 名称：**存档头信息**
- 说明：版本号与保存时间，由游戏写入。

### `rogue_mode / header / majorversion`

- 名称：**主版本号**
- 说明：存档格式主版本（当前为 2）。
- 取值：一般不要改

### `rogue_mode / header / version`

- 名称：**次版本号**
- 说明：存档数据版本（当前为 4）。
- 取值：一般不要改

### `rogue_mode / header / savetime`

- 名称：**保存时间**
- 说明：毫秒级 Unix 时间戳，游戏每次保存都会刷新。
- 取值：毫秒时间戳

### `rogue_mode / talentPoints`

- 名称：**天赋点发放记录**
- 说明：按来源记录的天赋点(reward points)发放情况，键是奖励来源 id（r 开头），值是该来源给了多少点。

### `rogue_mode / completedChallenges`

- 名称：**已完成挑战**
- 说明：键是挑战 id（c 开头），值是这条挑战的奖励；`compensated` 是补偿标记。

### `rogue_mode / completedChallenges / compensated`

- 名称：**补偿标记**
- 说明：是否给该玩家做过一次“进度补偿”（通常是修复丢档时的赠予）。1 = 已补偿。
- 取值：0 / 1

### `rogue_mode / veto`

- 名称：**被禁用的天赋**
- 说明：键是天赋图 id（p 开头），值为 1 表示该天赋在本次炼狱里被 veto(禁用)。

### `rogue_mode / vetoChallenges`

- 名称：**被禁用的挑战**
- 说明：键是挑战 id（c 开头），值为 1 表示该挑战被 veto。

### `rogue_mode / perks`

- 名称：**已获得天赋**
- 说明：键是天赋 id（p 开头），值是这条天赋的等级与耐久。

### `rogue_mode / ascension`

- 名称：**飞升（Ascension）数据**
- 说明：较新版本炼狱模式新增的“飞升”系统容器，目前只观察到 boons 一栏。

### `rogue_mode / ascension / boons`

- 名称：**飞升祝福**
- 说明：键是祝福 id（n 开头），值是这条飞升祝福的层数/状态（当前都是 0）。

### `TrainingData`

- 名称：**教学/训练数据**
- 说明：记录每个教学提示被触发过多少次，用于决定还要不要弹出提示。

### `campaign`

- 名称：**战役选择状态**
- 说明：哪些子战役的剧情已经看过、当前选中哪个子战役。

### `campaign / subcampaign_seens`

- 名称：**已看过的子战役**
- 说明：键是子战役代号，true 表示已经播放过它的开场/剧情。

### `campaign / version`

- 名称：**版本号**
- 说明：该文件的数据版本（游戏写入 2.00000）。
- 取值：一般不要改

### `campaign / selected_subcampaign`

- 名称：**当前选中的子战役**
- 说明：进入战役界面时默认选中的子战役代号。
- 取值：english / mongol / chinese / abbasid / moscow / hundred

### `campaign / loaded`

- 名称：**已加载标记**
- 说明：战役数据是否已成功加载过。
- 取值：true / false

### `campaign / created`

- 名称：**已创建标记**
- 说明：该战役进度文件是否已创建。
- 取值：true / false

### `campaign_progress`

- 名称：**战役进度**
- 说明：任务的解锁/完成/奖励状态。

### `campaign_progress / mission_unlocks`

- 名称：**已解锁任务**
- 说明：键是任务 id，true 表示该任务已解锁（可在战役界面选择）。

### `campaign_progress / mission_complete_timestamps`

- 名称：**任务完成时间戳**
- 说明：键是任务 id、值是完成时间。当前为空表（本档没有记录）。

### `campaign_progress / mission_rewards`

- 名称：**已领取的任务奖励**
- 说明：键是任务 id，true 表示该任务的一次性奖励已领取。

### `campaign_progress / next_mission_to_unlock`

- 名称：**下一个待解锁任务**
- 说明：通关当前任务后会自动解锁的任务 id。改成别的任务 id 可以改变推进方向。
- 取值：任务 id，例如 ang_chp1_york

### `campaign_progress / subcampaign_unlocks`

- 名称：**子战役解锁状态**
- 说明：键是子战役代号，true 表示该战役整章已解锁。

### `coat_of_arms`

- 名称：**纹章配色**
- 说明：纹章(coat of arms)各颜色槽位的色号与保存时间。

### `coat_of_arms / Outline_Colour`

- 名称：**描边颜色**
- 说明：纹章外描边使用的颜色值（游戏调色板编号，非标准 RGB）。
- 取值：整数色号

### `coat_of_arms / Sigil_Frame_Colour`

- 名称：**徽记外框颜色**
- 说明：徽记(sigil)外框颜色值。
- 取值：整数色号

### `coat_of_arms / Frame_Colour`

- 名称：**外框颜色**
- 说明：盾形外框颜色值。
- 取值：整数色号

### `coat_of_arms / Pattern_Colour`

- 名称：**底纹颜色**
- 说明：盾面底纹颜色值。
- 取值：整数色号

### `coat_of_arms / Sigil_Colour`

- 名称：**徽记颜色**
- 说明：徽记主体颜色值。
- 取值：整数色号

### `coat_of_arms / save_time`

- 名称：**保存时间**
- 说明：该纹章配置的保存时间（Unix 秒级时间戳）。
- 取值：秒级时间戳

### `flow`

- 名称：**界面流程状态**
- 说明：几个只在运行期有意义的开关；对存档内容本身没有长期影响。

### `flow / postGameState`

- 名称：**赛后状态**
- 说明：当前是否停留在赛后结算界面。

### `flow / matchStatsRequested`

- 名称：**已请求比赛统计**
- 说明：赛后面板是否已经请求过统计数据。

### `flow / spectatorMode`

- 名称：**观战模式**
- 说明：是否是观战者视角。

### `flow / leavingMatch`

- 名称：**正在离开对局**
- 说明：是否正在执行“离开对局”。

### `flow / requestLeaveMatch`

- 名称：**请求离开对局**
- 说明：是否已发出离开对局的请求。

## 三、按 id 生成的字段（通配规则）

下面这些字段的键是游戏生成的 id，规则按顺序匹配：

- `rogue_mode / perks / * / level` → **天赋等级**：该天赋当前的等级。等级越高效果越强，0 表示已获得但未升级。（取值：0–4（观察到的上限为 4））
- `rogue_mode / perks / * / durability` → **天赋耐久**：部分天赋带耐久（可消耗），0 表示满耐久/不适用。（取值：整数）
- `rogue_mode / perks / *` → **单条天赋**：一个已获得的天赋节点，下面有 level / durability 两个字段。
- `rogue_mode / talentPoints / * / points` → **该来源的天赋点**：这条奖励记录对应的天赋点数量。（取值：整数）
- `rogue_mode / talentPoints / *` → **天赋点来源**：一个奖励来源（r 开头的 id）及其发放的点数。
- `rogue_mode / completedChallenges / * / perkpoint` → **挑战奖励点数**：完成这条挑战奖励的天赋点(perk point)。（取值：整数）
- `rogue_mode / completedChallenges / *` → **单条已完成挑战**：一条已完成挑战及其奖励。
- `rogue_mode / veto / *` → **被禁用的天赋**：该天赋 id 被 veto(禁用)，值为 1。（取值：0 / 1）
- `rogue_mode / vetoChallenges / *` → **被禁用的挑战**：该挑战 id 被 veto，值为 1。（取值：0 / 1）
- `rogue_mode / ascension / boons / *` → **单条飞升祝福**：一条已获得的飞升祝福（n 开头的 id）及其层数，0 表示尚未叠加。（取值：整数）
- `TrainingData / * / timesMet` → **触发次数 timesMet**：这条教学提示已经被触发/展示过多少次。（取值：整数）
- `TrainingData / *` → **教学条目**：一个教学提示名（如 GatherWood / HighlightBarracksIcon）及其触发次数。
- `campaign / subcampaign_seens / *` → **子战役已看过**：该子战役的剧情是否已播放。
- `campaign_progress / mission_unlocks / *` → **任务已解锁**：该任务是否已解锁。（取值：true / false）
- `campaign_progress / mission_rewards / *` → **任务奖励已领取**：该任务的一次性奖励是否已领取。
- `campaign_progress / mission_complete_timestamps / *` → **任务完成时间**：该任务的完成时间戳。
- `campaign_progress / subcampaign_unlocks / *` → **子战役已解锁**：该子战役是否整章解锁。

## 四、任务 id 前缀对照

| 前缀 | 战役 |
| --- | --- |
| `ang_` | 英格兰·诺曼征服 |
| `abb_` | 阿拔斯·十字军 |
| `mon_` | 蒙古帝国 |
| `chi_` | 中国 |
| `hun_` | 百年战争（法兰西） |
| `gdm_` | 莫斯科（罗斯） |

## 五、子战役代号

| 代号 | 中文 |
| --- | --- |
| `abbasid` | 阿拔斯王朝 |
| `moscow` | 莫斯科（罗斯） |
| `chinese` | 中国 |
| `english` | 英格兰 |
| `mongol` | 蒙古 |
| `hundred` | 百年战争（法兰西） |
