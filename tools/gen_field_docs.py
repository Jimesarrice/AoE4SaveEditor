"""Generate docs/FIELDS.md from the field metadata (so docs never drift)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aoe4save import fields as fld
from aoe4save.datafiles import SPECS


def main():
    out = []
    out.append('# 帝国时代 IV datastore 字段说明\n')
    out.append('本文件由 `tools/gen_field_docs.py` 从 `aoe4save/fields.py` 的字段元数据自动生成，'
               '修改字段说明请改源码后重新生成。\n')
    out.append('## 一、文件一览\n')
    out.append('| 文件 | 内容 | 格式 | 云端副本 |')
    out.append('| --- | --- | --- | --- |')
    for s in SPECS:
        cloud = 'datastore\\cloud + Steam remote' if s.remote and s.cloud else \
                ('Steam remote' if s.remote else '无')
        out.append('| `%s` | %s | %s | %s |' % (s.name, s.title, s.kind.upper(), cloud))
    out.append('')
    for s in SPECS:
        out.append('### `%s` —— %s\n' % (s.name, s.title))
        out.append(s.desc + '\n')
    out.append('## 二、字段明细\n')
    out.append('路径相对于文件的“逻辑根”，即外层 `LuaDataStore` 里面的那一层。\n')
    for path, info in fld.EXACT.items():
        out.append('### `%s`\n' % ' / '.join(map(str, path)))
        out.append('- 名称：**%s**' % info.label)
        out.append('- 说明：%s' % info.desc)
        if info.hint:
            out.append('- 取值：%s' % info.hint)
        if info.advice:
            out.append('- 建议：%s' % info.advice)
        out.append('')
    out.append('## 三、按 id 生成的字段（通配规则）\n')
    out.append('下面这些字段的键是游戏生成的 id，规则按顺序匹配：\n')
    for pat, info in fld.PATTERNS:
        out.append('- `%s` → **%s**：%s%s'
                   % (' / '.join(pat), info.label, info.desc,
                      ('（取值：%s）' % info.hint) if info.hint else ''))
    out.append('')
    out.append('## 四、任务 id 前缀对照\n')
    out.append('| 前缀 | 战役 |')
    out.append('| --- | --- |')
    for k, v in fld.MISSION_PREFIX_CN.items():
        out.append('| `%s_` | %s |' % (k, v))
    out.append('')
    out.append('## 五、子战役代号\n')
    out.append('| 代号 | 中文 |')
    out.append('| --- | --- |')
    for k, v in fld.SUBCAMPAIGN_CN.items():
        out.append('| `%s` | %s |' % (k, v))
    text = '\n'.join(out) + '\n'
    dst = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs', 'FIELDS.md')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(text)
    print('written %s (%d bytes)' % (dst, len(text.encode('utf-8'))))


if __name__ == '__main__':
    main()
