"""Locate AoE4 save folders, users and the matching Steam Cloud mirrors."""
import os
from dataclasses import dataclass
from pathlib import Path

STEAM_APPID = '1466860'
STEAM64_BASE = 76561197960265728          # steamid64 = base + 32-bit account id
GAME_DIR_NAME = 'Age of Empires IV'
DATASTORE = 'datastore'


@dataclass
class User:
    steamid: str
    datastore: Path
    cloud: Path = None
    steam_remote: Path = None

    def label(self):
        parts = [self.steamid]
        if self.cloud:
            parts.append('含 cloud 副本')
        if self.steam_remote:
            parts.append('Steam 云端可写')
        return '  |  '.join(parts)


def _documents_candidates():
    home = Path(os.path.expanduser('~'))
    outs = [home / 'Documents']
    for env in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial'):
        v = os.environ.get(env)
        if v:
            outs.append(Path(v) / 'Documents')
    outs.append(home / 'OneDrive' / 'Documents')
    seen, res = set(), []
    for d in outs:
        if d not in seen:
            seen.add(d)
            res.append(d)
    return res


def save_root_candidates():
    """All plausible ...\\My Games\\Age of Empires IV\\Users directories."""
    outs = []
    for docs in _documents_candidates():
        outs.append(docs / 'My Games' / GAME_DIR_NAME / 'Users')
    return outs


def find_save_root():
    for p in save_root_candidates():
        if p.is_dir():
            return p
    return None


def find_steam_root():
    # 1) registry
    try:
        import winreg
        for hive, key in ((winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam'),
                          (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node\Valve\Steam'),
                          (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Valve\Steam')):
            try:
                with winreg.OpenKey(hive, key) as k:
                    v, _ = winreg.QueryValueEx(k, 'SteamPath')
                    p = Path(str(v).replace('/', '\\'))
                    if p.is_dir():
                        return p
            except OSError:
                continue
    except ImportError:
        pass
    # 2) common install locations
    drives = [os.environ.get('SystemDrive', 'C:')] + \
             ['%s:' % c for c in 'DEFGHIJKLMNOPQRSTUVWXYZ']
    for d in drives:
        for sub in (r'\Program Files (x86)\Steam', r'\Program Files\Steam', r'\Steam', r'\SteamLibrary'):
            p = Path(d + sub)
            if (p / 'userdata').is_dir():
                return p
    return None


def steam_account_id(steamid64):
    return int(steamid64) - STEAM64_BASE


def steam_remote_dir(steam_root, steamid64):
    if not steam_root:
        return None
    p = Path(steam_root) / 'userdata' / str(steam_account_id(steamid64)) / STEAM_APPID / 'remote'
    return p if p.is_dir() else None


def make_user(users_dir, steamid, steam_root=None):
    ds = Path(users_dir) / str(steamid) / DATASTORE
    if not ds.is_dir():
        return None
    cloud = ds / 'cloud'
    return User(steamid=str(steamid), datastore=ds,
                cloud=cloud if cloud.is_dir() else None,
                steam_remote=steam_remote_dir(steam_root, steamid))


def list_users(users_dir, steam_root=None):
    """Every numeric <SteamID64> folder that has a datastore directory."""
    out = []
    try:
        entries = sorted(Path(users_dir).iterdir())
    except OSError:
        return out
    for p in entries:
        if p.is_dir() and p.name.isdigit():
            u = make_user(users_dir, p.name, steam_root)
            if u:
                out.append(u)
    return out


def detect(steam_root=None):
    """Return (users_dir_or_None, steam_root_or_None, [User])."""
    users_dir = find_save_root()
    steam_root = steam_root or find_steam_root()
    users = list_users(users_dir, steam_root) if users_dir else []
    return users_dir, steam_root, users
