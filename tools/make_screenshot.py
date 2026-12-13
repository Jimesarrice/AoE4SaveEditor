"""Generate a privacy-safe screenshot for docs/screenshot.png.

It copies the current save into a temp folder under a fake SteamID64, opens the
editor on it (demo mode), and keeps the window open long enough for an external
screen grab.  Nothing in the real save folder is modified.

    python tools/make_screenshot.py          # 打开演示窗口（Ctrl+C 或关窗口结束）
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aoe4save import crypto, locate, store
from aoe4save.datafiles import BY_NAME, SPECS
from aoe4save.gui import App

DEMO_STEAMID = '76561198000000000'


class DemoApp(App):
    def __init__(self, demo_user):
        self._demo_user = demo_user
        super().__init__()

    def initial_detect(self):
        u = self._demo_user
        self.users = [u]
        self.users_dir = Path(u.datastore).parent.parent
        self.dir_var.set(str(self.users_dir))
        self.steam_var.set('Steam 目录：演示模式（不写入云端）')
        self.user_combo['values'] = [u.label()]
        self.user_combo.current(0)
        self.load_user(u)
        self.log('演示模式：使用临时副本 %s' % u.datastore)
        self.log('示例操作：把 favor 设为 50000 —— 选中 favor 后点「应用修改」')


def build_demo():
    users_dir, _steam, users = locate.detect()
    if not users:
        raise SystemExit('没有检测到真实存档，无法生成演示数据')
    src = users[0]
    root = Path(tempfile.mkdtemp(prefix='aoe4-demo-')) / 'Users'
    ds = root / DEMO_STEAMID / 'datastore'
    ds.mkdir(parents=True, exist_ok=True)
    # 逐个复制：.rlc 用真实 SteamID64 解密后，改用演示 ID 重新加密，避免泄露真实 ID
    for spec in SPECS:
        s = Path(src.datastore) / spec.name
        if s.is_file():
            if spec.kind == 'rlc':
                plain = crypto.decrypt_rlc(s.read_bytes(), src.steamid)[0]
                (ds / spec.name).write_bytes(crypto.encrypt_rlc(plain, DEMO_STEAMID))
            else:
                shutil.copy2(s, ds / spec.name)
    if (Path(src.datastore) / 'cloud').is_dir():
        shutil.copytree(Path(src.datastore) / 'cloud', ds / 'cloud')
        for f in (ds / 'cloud').glob('*.rlc'):
            plain = crypto.decrypt_rlc(f.read_bytes(), src.steamid)[0]
            f.write_bytes(crypto.encrypt_rlc(plain, DEMO_STEAMID))
    user = locate.User(steamid=DEMO_STEAMID, datastore=ds,
                       cloud=ds / 'cloud' if (ds / 'cloud').is_dir() else None,
                       steam_remote=None)
    # 让截图里有一个好看的数值
    spec = BY_NAME['rogue_mode.rlc']
    doc = store.DatastoreFile(ds / spec.name, spec, DEMO_STEAMID).load()
    try:
        doc.set(('rogue_mode', 'favor'), 50000)
        blob, _mode = doc.build()
        (ds / spec.name).write_bytes(blob)
    except Exception:
        pass
    return user


def main():
    user = build_demo()
    app = DemoApp(user)
    app.mainloop()
    try:
        shutil.rmtree(Path(user.datastore).parent.parent, ignore_errors=True)
    except Exception:
        pass


if __name__ == '__main__':
    main()
