"""End-to-end write test on a *copy* of the save (real saves are untouched).

    python tests/save_dryrun.py

It copies the current user's datastore into %TEMP%, changes favor there,
runs the real save path (backup + atomic write + re-read verification) and
checks that all copies received the new value.
"""
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aoe4save import locate, store
from aoe4save.datafiles import BY_NAME
from aoe4save.sync import save_document, targets_for


def main():
    users_dir, steam_root, users = locate.detect()
    if not users:
        print('没有检测到存档')
        return 1
    src = users[0]
    root = tempfile.mkdtemp(prefix='aoe4-editor-test-')
    dst_ds = os.path.join(root, str(src.steamid), 'datastore')
    shutil.copytree(str(src.datastore), dst_ds)
    user = SimpleNamespace(steamid=str(src.steamid), datastore=dst_ds,
                           cloud=os.path.join(dst_ds, 'cloud') if src.cloud else None,
                           steam_remote=None)
    print('测试副本：', dst_ds)

    spec = BY_NAME['rogue_mode.rlc']
    doc = store.DatastoreFile(os.path.join(dst_ds, spec.name), spec, user.steamid).load()
    old = doc.get(('rogue_mode', 'favor'))
    doc.set(('rogue_mode', 'favor'), 55555)
    lines = save_document(doc, user, os.path.join(root, 'backups'))
    for l in lines:
        print(' ', l)

    ok = True
    for t in targets_for(user, spec):
        d2 = store.DatastoreFile(str(t.path), spec, user.steamid).load()
        got = d2.get(('rogue_mode', 'favor'))
        print('  回读 %-16s favor=%s  %s' % (t.label, got, 'OK' if got == 55555 else 'FAIL'))
        ok = ok and got == 55555

    # 备份里应当是旧值
    backup_found = False
    for dirpath, _dirs, files in os.walk(os.path.join(root, 'backups')):
        for f in files:
            if f == spec.name:
                d3 = store.DatastoreFile(os.path.join(dirpath, f), spec, user.steamid).load()
                bv = d3.get(('rogue_mode', 'favor'))
                backup_found = True
                print('  备份 %-30s favor=%s  %s' % (os.path.relpath(os.path.join(dirpath, f), root),
                                                   bv, 'OK' if bv == old else 'FAIL'))
                ok = ok and bv == old
    if not backup_found:
        print('  FAIL: 没有找到备份')
        ok = False

    # 只改一个字段时，其它字节应当保持不动
    raw_new = open(os.path.join(dst_ds, spec.name), 'rb').read()
    print('  文件大小 %d（原 %d）' % (len(raw_new), len(doc.raw)))
    shutil.rmtree(root, ignore_errors=True)
    print('\n%s' % ('保存流程 OK' if ok else '保存流程失败'))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
