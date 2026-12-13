"""Write a rebuilt datastore file to every place the game may read it from.

Three copies exist for the cloud-synced files:
  1. <Users>/<SteamID64>/datastore/<name>            (the game reads this one)
  2. <Users>/<SteamID64>/datastore/cloud/<name>      (Steam 云同步用的本地镜像)
  3. <Steam>/userdata/<accountid>/1466860/remote/<name-without-ext>
Copy 1 alone is not enough: at startup the game/Steam may pull the cloud copy
back over it, so all existing copies have to stay in sync.
"""
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from . import chunkformat as cf
from . import crypto


@dataclass
class Target:
    path: Path
    label: str
    role: str            # datastore | cloud | remote


def targets_for(user, spec):
    out = [Target(Path(user.datastore) / spec.name, '游戏存档目录', 'datastore')]
    if spec.cloud and user.cloud:
        out.append(Target(Path(user.cloud) / spec.name, 'datastore\\cloud 副本', 'cloud'))
    if spec.remote and user.steam_remote:
        out.append(Target(Path(user.steam_remote) / spec.remote, 'Steam 云端 remote', 'remote'))
    return out


def _atomic_write(path, blob):
    path = Path(path)
    tmp = path.with_name(path.name + '.tmp-editor')
    with open(tmp, 'wb') as f:
        f.write(blob)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _backup(path, backup_root, role):
    path = Path(path)
    if not path.is_file():
        return None
    dst_dir = Path(backup_root) / role
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / path.name
    shutil.copy2(path, dst)
    return dst


def verify_blob(blob, spec, steamid):
    """Parse the bytes we are about to write, to be sure they are readable."""
    if spec.kind == 'rlt':
        cf.parse_text(blob.decode('utf-8'))
        return
    if spec.kind == 'rlc':
        plain, _k, _iv = crypto.decrypt_rlc(blob, steamid)
    else:
        plain = blob
    cf.parse_binary(plain, 5 if spec.kind == 'rlc' else 1)


def save_document(doc, user, backup_root, log=None):
    """Rebuild `doc`, back up and write every target.  Returns list of messages."""
    lines = []

    def emit(s):
        lines.append(s)
        if log:
            log(s)

    blob, mode = doc.build()
    verify_blob(blob, doc.spec, user.steamid)
    emit('[%s] %s，%d 字节' % (doc.spec.name, mode, len(blob)))

    stamp = time.strftime('%Y%m%d-%H%M%S')
    root = Path(backup_root) / stamp / doc.spec.name.replace('.', '_')
    targets = targets_for(user, doc.spec)
    for t in targets:
        if t.path.is_file():
            b = _backup(t.path, root, t.role)
            if b:
                emit('  备份 %-18s -> %s' % (t.label, b))
    for t in targets:
        try:
            t.path.parent.mkdir(parents=True, exist_ok=True)
            _atomic_write(t.path, blob)
            emit('  写入 %-18s %s' % (t.label, t.path))
        except OSError as e:
            emit('  !! 写入失败 %s：%s' % (t.label, e))
            raise
    return lines
