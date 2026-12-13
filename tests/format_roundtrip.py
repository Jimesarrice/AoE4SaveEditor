"""Byte-level round-trip test: rebuild every datastore file without edits and
compare with the original bytes.  Nothing is written to disk.

    python tests/format_roundtrip.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aoe4save import chunkformat as cf
from aoe4save import crypto, locate, store
from aoe4save.datafiles import SPECS


def check_binary(name, raw, sid, header_len):
    plain = crypto.decrypt_rlc(raw, sid)[0] if name.endswith('.rlc') else raw
    parsed = cf.parse_binary(plain, header_len)
    rebuilt = cf.serialize_binary(parsed.tree, parsed)
    return rebuilt == plain, parsed.body_count, len(plain), len(rebuilt)


def check_text(name, raw):
    tree = cf.parse_text(raw.decode('utf-8-sig'))
    out = cf.render_text(tree).encode('utf-8')
    return out == raw, len(tree), len(raw), len(out)


def main():
    users_dir, steam_root, users = locate.detect()
    if not users:
        print('没有检测到存档')
        return 1
    user = users[0]
    print('用户 %s' % user.steamid)
    bad = 0
    for spec in SPECS:
        p = os.path.join(str(user.datastore), spec.name)
        if not os.path.isfile(p):
            print('%-22s 跳过' % spec.name)
            continue
        raw = open(p, 'rb').read()
        if spec.kind == 'rlt':
            ok, n, a, b = check_text(spec.name, raw)
            extra = '顶层项 %d' % n
        else:
            ok, bodies, a, b = check_binary(spec.name, raw, user.steamid,
                                            5 if spec.kind == 'rlc' else 1)
            extra = '表体 %d' % bodies
        print('%-22s 原 %-5d 重建 %-5d  %s  (%s)' % (spec.name, a, b,
                                                    '逐字节一致' if ok else '不一致', extra))
        if not ok:
            bad += 1
    print('\n%s' % ('全部通过：读写实现与原文件逐字节等价' if bad == 0 else '%d 个文件不一致' % bad))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
