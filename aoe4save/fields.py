"""Field metadata: Chinese labels, explanations and editing hints.

Paths are relative to the *logical root* of a datastore, i.e. the value of the
outer `LuaDataStore` wrapper:

    rogue_mode.rlc            -> ('rogue_mode', 'favor')
    TrainingData.rld          -> ('TrainingData', 'GatherWood', 'timesMet')
    campaign_progress.rlt     -> ('campaign_progress', 'mission_unlocks', 'ang_chp1_york')

A '*' segment matches any single key (used for id-keyed maps).
"""

SUBCAMPAIGN_CN = {
    'abbasid': '阿拔斯王朝',
    'moscow': '莫斯科（罗斯）',
    'chinese': '中国',
    'english': '英格兰',
    'mongol': '蒙古',
    'hundred': '百年战争（法兰西）',
}

# 任务 id 前缀 -> 所属战役；用于把 ang_chp1_york 这类 id 显示得更可读
MISSION_PREFIX_CN = {
    'ang': '英格兰·诺曼征服',
    'abb': '阿拔斯·十字军',
    'mon': '蒙古帝国',
    'chi': '中国',
    'hun': '百年战争（法兰西）',
    'gdm': '莫斯科（罗斯）',
}


def mission_label(mid):
    """Return a human hint for a mission id such as ang_chp1_york."""
    pre = str(mid).split('_')[0]
    return MISSION_PREFIX_CN.get(pre, pre)


class FieldInfo:
    __slots__ = ('label', 'desc', 'kind', 'hint', 'advice')

    def __init__(self, label, desc, kind='', hint='', advice=''):
        self.label = label
        self.desc = desc
        self.kind = kind
        self.hint = hint
        self.advice = advice

    def text(self):
        parts = [self.label]
        if self.hint:
            parts.append('（%s）' % self.hint)
        out = '【%s】\n%s' % ('  '.join(parts), self.desc)
        if self.advice:
            out += '\n\n建议：' + self.advice
        return out


# --------------------------------------------------------------------------
# 精确路径
# --------------------------------------------------------------------------
EXACT = {
    # ---------------- 炼狱模式 rogue_mode ----------------
    ('rogue_mode',): FieldInfo(
        '炼狱模式（Crucible）存档根', '整个炼狱模式的进度表，下面每一项都可以单独修改。', 'table'),
    ('rogue_mode', 'favor'): FieldInfo(
        '恩惠余额 favor', '炼狱模式里可直接消费的“恩惠”货币余额。重掷/购买选项、部分天赋操作会消耗它；'
        '数值是游戏每次保存时原样写回的累计余额，与存档里其它字段没有可推导的公式关系。',
        'int', '整数，0 起', '常用改法：改成 50000，进游戏即可消费。'),
    ('rogue_mode', 'favor_pool_conqueror'): FieldInfo(
        '征服者难度奖池', '按难度结算的恩惠奖池，含当前池值和池上限。', 'table'),
    ('rogue_mode', 'favor_pool_conqueror', 'favor'): FieldInfo(
        '奖池当前值', '征服者难度奖池里已累积的恩惠。', 'int', '整数'),
    ('rogue_mode', 'favor_pool_conqueror', 'favor_cap'): FieldInfo(
        '奖池上限 favor_cap', '该奖池可累积的最大值。只影响奖池，不会夹住顶层的 favor 余额。',
        'int', '整数', '想让奖池继续涨，把它一起调大。'),
    ('rogue_mode', 'dailybonustime'): FieldInfo(
        '每日奖励计时', '每日奖励(首胜/每日加成)的计时字段。单位尚未完全确认（不是毫秒时间戳，'
        '换算成秒约 6 年，更像“某个自定义纪元下的秒数/分钟数”）。',
        'int', '整数', '改动它可能重置每日奖励冷却；没有把握时建议不要动。'),
    ('rogue_mode', 'completedDifficulty'): FieldInfo(
        '已通关最高难度', '玩家在炼狱模式里通关过的最高难度等级（观察值为 7）。',
        'int', '0–7 左右', '调大可能解锁高难度相关奖励；超过游戏定义的难度可能被忽略。'),
    ('rogue_mode', 'header'): FieldInfo(
        '存档头信息', '版本号与保存时间，由游戏写入。', 'table'),
    ('rogue_mode', 'header', 'majorversion'): FieldInfo(
        '主版本号', '存档格式主版本（当前为 2）。', 'int', '一般不要改'),
    ('rogue_mode', 'header', 'version'): FieldInfo(
        '次版本号', '存档数据版本（当前为 4）。', 'int', '一般不要改'),
    ('rogue_mode', 'header', 'savetime'): FieldInfo(
        '保存时间', '毫秒级 Unix 时间戳，游戏每次保存都会刷新。', 'int', '毫秒时间戳'),
    ('rogue_mode', 'talentPoints'): FieldInfo(
        '天赋点发放记录', '按来源记录的天赋点(reward points)发放情况，键是奖励来源 id（r 开头），'
        '值是该来源给了多少点。', 'table'),
    ('rogue_mode', 'completedChallenges'): FieldInfo(
        '已完成挑战', '键是挑战 id（c 开头），值是这条挑战的奖励；`compensated` 是补偿标记。', 'table'),
    ('rogue_mode', 'completedChallenges', 'compensated'): FieldInfo(
        '补偿标记', '是否给该玩家做过一次“进度补偿”（通常是修复丢档时的赠予）。1 = 已补偿。',
        'int', '0 / 1'),
    ('rogue_mode', 'veto'): FieldInfo(
        '被禁用的天赋', '键是天赋图 id（p 开头），值为 1 表示该天赋在本次炼狱里被 veto(禁用)。', 'table'),
    ('rogue_mode', 'vetoChallenges'): FieldInfo(
        '被禁用的挑战', '键是挑战 id（c 开头），值为 1 表示该挑战被 veto。', 'table'),
    ('rogue_mode', 'perks'): FieldInfo(
        '已获得天赋', '键是天赋 id（p 开头），值是这条天赋的等级与耐久。', 'table'),
    ('rogue_mode', 'ascension'): FieldInfo(
        '飞升（Ascension）数据', '较新版本炼狱模式新增的“飞升”系统容器，目前只观察到 boons 一栏。', 'table'),
    ('rogue_mode', 'ascension', 'boons'): FieldInfo(
        '飞升祝福', '键是祝福 id（n 开头），值是这条飞升祝福的层数/状态（当前都是 0）。', 'table'),

    # ---------------- 教学数据 TrainingData ----------------
    ('TrainingData',): FieldInfo(
        '教学/训练数据', '记录每个教学提示被触发过多少次，用于决定还要不要弹出提示。', 'table'),

    # ---------------- 战役选择 campaign ----------------
    ('campaign',): FieldInfo(
        '战役选择状态', '哪些子战役的剧情已经看过、当前选中哪个子战役。', 'table'),
    ('campaign', 'subcampaign_seens'): FieldInfo(
        '已看过的子战役', '键是子战役代号，true 表示已经播放过它的开场/剧情。', 'table'),
    ('campaign', 'version'): FieldInfo(
        '版本号', '该文件的数据版本（游戏写入 2.00000）。', 'float', '一般不要改'),
    ('campaign', 'selected_subcampaign'): FieldInfo(
        '当前选中的子战役', '进入战役界面时默认选中的子战役代号。',
        'str', 'english / mongol / chinese / abbasid / moscow / hundred'),
    ('campaign', 'loaded'): FieldInfo(
        '已加载标记', '战役数据是否已成功加载过。', 'bool', 'true / false'),
    ('campaign', 'created'): FieldInfo(
        '已创建标记', '该战役进度文件是否已创建。', 'bool', 'true / false'),

    # ---------------- 战役进度 campaign_progress ----------------
    ('campaign_progress',): FieldInfo(
        '战役进度', '任务的解锁/完成/奖励状态。', 'table'),
    ('campaign_progress', 'mission_unlocks'): FieldInfo(
        '已解锁任务', '键是任务 id，true 表示该任务已解锁（可在战役界面选择）。', 'table'),
    ('campaign_progress', 'mission_complete_timestamps'): FieldInfo(
        '任务完成时间戳', '键是任务 id、值是完成时间。当前为空表（本档没有记录）。', 'table'),
    ('campaign_progress', 'mission_rewards'): FieldInfo(
        '已领取的任务奖励', '键是任务 id，true 表示该任务的一次性奖励已领取。', 'table'),
    ('campaign_progress', 'next_mission_to_unlock'): FieldInfo(
        '下一个待解锁任务', '通关当前任务后会自动解锁的任务 id。改成别的任务 id 可以改变推进方向。',
        'str', '任务 id，例如 ang_chp1_york'),
    ('campaign_progress', 'subcampaign_unlocks'): FieldInfo(
        '子战役解锁状态', '键是子战役代号，true 表示该战役整章已解锁。', 'table'),

    # ---------------- 纹章 coat_of_arms ----------------
    ('coat_of_arms',): FieldInfo(
        '纹章配色', '纹章(coat of arms)各颜色槽位的色号与保存时间。', 'table'),
    ('coat_of_arms', 'Outline_Colour'): FieldInfo(
        '描边颜色', '纹章外描边使用的颜色值（游戏调色板编号，非标准 RGB）。', 'float', '整数色号'),
    ('coat_of_arms', 'Sigil_Frame_Colour'): FieldInfo(
        '徽记外框颜色', '徽记(sigil)外框颜色值。', 'float', '整数色号'),
    ('coat_of_arms', 'Frame_Colour'): FieldInfo(
        '外框颜色', '盾形外框颜色值。', 'float', '整数色号'),
    ('coat_of_arms', 'Pattern_Colour'): FieldInfo(
        '底纹颜色', '盾面底纹颜色值。', 'float', '整数色号'),
    ('coat_of_arms', 'Sigil_Colour'): FieldInfo(
        '徽记颜色', '徽记主体颜色值。', 'float', '整数色号'),
    ('coat_of_arms', 'save_time'): FieldInfo(
        '保存时间', '该纹章配置的保存时间（Unix 秒级时间戳）。', 'float', '秒级时间戳'),

    # ---------------- 界面流程 flow ----------------
    ('flow',): FieldInfo(
        '界面流程状态', '几个只在运行期有意义的开关；对存档内容本身没有长期影响。', 'table'),
    ('flow', 'postGameState'): FieldInfo(
        '赛后状态', '当前是否停留在赛后结算界面。', 'bool'),
    ('flow', 'matchStatsRequested'): FieldInfo(
        '已请求比赛统计', '赛后面板是否已经请求过统计数据。', 'bool'),
    ('flow', 'spectatorMode'): FieldInfo(
        '观战模式', '是否是观战者视角。', 'bool'),
    ('flow', 'leavingMatch'): FieldInfo(
        '正在离开对局', '是否正在执行“离开对局”。', 'bool'),
    ('flow', 'requestLeaveMatch'): FieldInfo(
        '请求离开对局', '是否已发出离开对局的请求。', 'bool'),
}

# --------------------------------------------------------------------------
# 通配规则（按顺序匹配，先命中先用）
# --------------------------------------------------------------------------
PATTERNS = [
    (('rogue_mode', 'perks', '*', 'level'), FieldInfo(
        '天赋等级', '该天赋当前的等级。等级越高效果越强，0 表示已获得但未升级。',
        'int', '0–4（观察到的上限为 4）', '改成 4 可把所有已获天赋直接满级。')),
    (('rogue_mode', 'perks', '*', 'durability'), FieldInfo(
        '天赋耐久', '部分天赋带耐久（可消耗），0 表示满耐久/不适用。', 'int', '整数')),
    (('rogue_mode', 'perks', '*'), FieldInfo(
        '单条天赋', '一个已获得的天赋节点，下面有 level / durability 两个字段。', 'table')),
    (('rogue_mode', 'talentPoints', '*', 'points'), FieldInfo(
        '该来源的天赋点', '这条奖励记录对应的天赋点数量。', 'int', '整数')),
    (('rogue_mode', 'talentPoints', '*'), FieldInfo(
        '天赋点来源', '一个奖励来源（r 开头的 id）及其发放的点数。', 'table')),
    (('rogue_mode', 'completedChallenges', '*', 'perkpoint'), FieldInfo(
        '挑战奖励点数', '完成这条挑战奖励的天赋点(perk point)。', 'int', '整数', '调大它不会自动发放，需要游戏重新结算。')),
    (('rogue_mode', 'completedChallenges', '*'), FieldInfo(
        '单条已完成挑战', '一条已完成挑战及其奖励。', 'table')),
    (('rogue_mode', 'veto', '*'), FieldInfo(
        '被禁用的天赋', '该天赋 id 被 veto(禁用)，值为 1。', 'int', '0 / 1')),
    (('rogue_mode', 'vetoChallenges', '*'), FieldInfo(
        '被禁用的挑战', '该挑战 id 被 veto，值为 1。', 'int', '0 / 1')),
    (('rogue_mode', 'ascension', 'boons', '*'), FieldInfo(
        '单条飞升祝福', '一条已获得的飞升祝福（n 开头的 id）及其层数，0 表示尚未叠加。', 'int', '整数')),

    (('TrainingData', '*', 'timesMet'), FieldInfo(
        '触发次数 timesMet', '这条教学提示已经被触发/展示过多少次。', 'int', '整数',
        '改成 0 可以让该提示重新出现。')),
    (('TrainingData', '*'), FieldInfo(
        '教学条目', '一个教学提示名（如 GatherWood / HighlightBarracksIcon）及其触发次数。', 'table')),

    (('campaign', 'subcampaign_seens', '*'), FieldInfo(
        '子战役已看过', '该子战役的剧情是否已播放。', 'bool')),
    (('campaign_progress', 'mission_unlocks', '*'), FieldInfo(
        '任务已解锁', '该任务是否已解锁。', 'bool', 'true / false', '想全部解锁就把每一项都设为 true。')),
    (('campaign_progress', 'mission_rewards', '*'), FieldInfo(
        '任务奖励已领取', '该任务的一次性奖励是否已领取。', 'bool')),
    (('campaign_progress', 'mission_complete_timestamps', '*'), FieldInfo(
        '任务完成时间', '该任务的完成时间戳。', '')),
    (('campaign_progress', 'subcampaign_unlocks', '*'), FieldInfo(
        '子战役已解锁', '该子战役是否整章解锁。', 'bool')),
]


def explain(path):
    """Return FieldInfo for a logical path (tuple of keys)."""
    path = tuple(path)
    if path in EXACT:
        return EXACT[path]
    for pat, info in PATTERNS:
        if len(pat) != len(path):
            continue
        if all(a == '*' or a == b for a, b in zip(pat, path)):
            return info
    if not path:
        return FieldInfo('根节点', '整个文件的数据表。', 'table')
    key = path[-1]
    head = path[0] if path else ''
    # 战役进度里的任务/子战役 id：补一句可读的来源
    if head == 'campaign_progress' and len(path) == 3:
        if path[1] == 'subcampaign_unlocks':
            return FieldInfo(str(SUBCAMPAIGN_CN.get(key, key)),
                             '子战役「%s」是否整章解锁。' % SUBCAMPAIGN_CN.get(key, key), 'bool')
        if path[1] in ('mission_unlocks', 'mission_rewards', 'mission_complete_timestamps'):
            what = {'mission_unlocks': '是否已解锁',
                    'mission_rewards': '奖励是否已领取',
                    'mission_complete_timestamps': '完成时间戳'}[path[1]]
            return FieldInfo(str(key), '任务「%s」，属于%s。' % (key, mission_label(key)), 'bool')
    if head == 'campaign' and len(path) == 3 and path[1] == 'subcampaign_seens':
        return FieldInfo(str(SUBCAMPAIGN_CN.get(key, key)),
                         '子战役「%s」的剧情是否已播放。' % SUBCAMPAIGN_CN.get(key, key), 'bool')
    return FieldInfo(str(key), '未收录的字段（可能来自游戏新版本）。')
