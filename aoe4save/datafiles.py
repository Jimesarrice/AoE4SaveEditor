"""Which datastore files we know about, and where copies of them live."""


class FileSpec:
    __slots__ = ('name', 'kind', 'title', 'desc', 'cloud', 'remote')

    def __init__(self, name, kind, title, desc, cloud, remote):
        self.name = name        # file name inside the datastore folder
        self.kind = kind        # 'rlc' | 'rld' | 'rlt'
        self.title = title      # short Chinese title
        self.desc = desc        # one paragraph explanation
        self.cloud = cloud      # does datastore\cloud\ hold a copy?
        self.remote = remote    # Steam Cloud remote file name (no extension) or None


SPECS = [
    FileSpec('rogue_mode.rlc', 'rlc', '炼狱模式进度',
             'Crucible/炼狱模式的存档：恩惠(favor)、已获天赋、已完成挑战、奖池、难度等。'
             '该文件是 AES-256-CBC 加密的分块流，密钥由你的 SteamID64 派生。',
             True, 'rogue_mode'),
    FileSpec('campaign_progress.rlt', 'rlt', '战役进度',
             '战役任务的解锁/完成情况、奖励领取、下一个要解锁的任务、各子战役是否解锁。纯文本 Lua 表。',
             True, 'campaign_progress'),
    FileSpec('campaign.rlt', 'rlt', '战役选择',
             '哪些子战役的过场/剧情已经看过、当前选中的子战役、版本号等。',
             False, 'campaign'),
    FileSpec('coat_of_arms.rlt', 'rlt', '纹章配色',
             '玩家纹章(coat of arms)的各个颜色槽位色号与保存时间。',
             True, 'coat_of_arms'),
    FileSpec('TrainingData.rld', 'rld', '教学/训练数据',
             '每个教学提示(如 HighlightBarracksIcon)被触发过多少次(timesMet)。二进制分块流。',
             False, None),
    FileSpec('flow.rlt', 'rlt', '界面流程状态',
             '主界面/对局流程的开关位：是否处于赛后、是否请求了比赛统计、是否观战、是否正在退出等。',
             False, None),
]

BY_NAME = {s.name: s for s in SPECS}
