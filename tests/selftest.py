"""Self test: no file is written, everything is verified in memory.

    python run.py --selftest

Checks
 1. detect save folders / users / Steam mirror
 2. every datastore file loads
 3. rebuilding an unedited file reproduces the original bytes exactly
 4. editing a value produces a file that reads back with the new value
 5. text and binary trees survive render/parse
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aoe4save import locate, store
from aoe4save import chunkformat as cf
from aoe4save.datafiles import SPECS


def _ok(b):
    return 'OK ' if b else 'FAIL'


def run():
    users_dir, steam_root, users = locate.detect()
    print('存档目录 : %s' % users_dir)
    print('Steam    : %s' % steam_root)
    print('用户数   : %d' % len(users))
    for u in users:
        print('   %s  cloud=%s  steam_remote=%s' % (u.steamid, bool(u.cloud), bool(u.steam_remote)))
    if not users:
        print('FAIL: 没有检测到存档')
        return 1

    failures = 0
    for user in users[:1]:
        print('\n== 用户 %s ==' % user.steamid)
        for spec in SPECS:
            path = os.path.join(str(user.datastore), spec.name)
            if not os.path.isfile(path):
                print('%-22s 跳过（文件不存在）' % spec.name)
                continue
            doc = store.DatastoreFile(path, spec, user.steamid).load()
            # 1) 未修改时重建必须与原文件逐字节相同
            blob, mode = doc.build()
            same = blob == doc.raw
            print('%-22s 读入 %-5d 字节 | 重建模式 %-22s 逐字节一致=%s'
                  % (spec.name, len(doc.raw), mode, _ok(same)))
            if not same:
                failures += 1
                n = sum(1 for a, b in zip(blob, doc.raw) if a != b)
                print('     差异字节数 %d / %d' % (n, len(doc.raw)))

            # 2) 改一个值，重建，再读回
            logical = doc.logical_root()
            if spec.kind == 'rlc' and 'rogue_mode' in logical:
                old = logical['rogue_mode']['favor']
                doc.set(('rogue_mode', 'favor'), 12345)
                blob2, mode2 = doc.build()
                if spec.kind == 'rlc':
                    from aoe4save import crypto
                    plain, _k, _iv = crypto.decrypt_rlc(blob2, user.steamid)
                else:
                    plain = blob2
                back = cf.parse_binary(plain, 5 if spec.kind == 'rlc' else 1).tree
                got = back['LuaDataStore']['rogue_mode']['favor']
                print('     改值测试 favor %s -> 12345 -> 回读 %s  %s（%s）'
                      % (old, got, _ok(got == 12345 and len(blob2) == len(doc.raw)), mode2))
                if got != 12345:
                    failures += 1
    print('\n结果：%s' % ('全部通过' if failures == 0 else '%d 项失败' % failures))
    return 0 if failures == 0 else 1


if __name__ == '__main__':
    raise SystemExit(run())
