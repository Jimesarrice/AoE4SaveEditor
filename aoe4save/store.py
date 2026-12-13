"""Load / edit / rebuild one datastore file, with verification."""
import copy
import os
import struct

from . import chunkformat as cf
from . import crypto
from .datafiles import BY_NAME


class DatastoreFile:
    """One datastore file (text .rlt or binary .rld/.rlc)."""

    def __init__(self, path, spec, steamid):
        self.path = str(path)
        self.spec = spec
        self.steamid = str(steamid)
        self.raw = b''
        self.plain = b''
        self.text = None
        self.parsed = None          # cf.Parsed for binary files
        self.tree = None            # editable tree
        self.orig_tree = None       # snapshot for diff / minimal patch
        self.wrapper = None         # 'LuaDataStore' when the tree is wrapped
        self.error = None
        self.loaded = False

    # ------------------------------------------------------------------ load
    def load(self):
        with open(self.path, 'rb') as f:
            self.raw = f.read()
        kind = self.spec.kind
        if kind == 'rlt':
            self.text = self.raw.decode('utf-8-sig', 'replace')
            self.tree = cf.parse_text(self.text)
            self.wrapper = None
        else:
            if kind == 'rlc':
                self.plain, _key, _iv = crypto.decrypt_rlc(self.raw, self.steamid)
                header_len = 5
            else:                                    # rld
                self.plain = self.raw
                header_len = 1
            self.parsed = cf.parse_binary(self.plain, header_len)
            self.tree = self.parsed.tree
            self.wrapper = 'LuaDataStore' if list(self.tree) == ['LuaDataStore'] else None
        self.orig_tree = copy.deepcopy(self.tree)
        self.loaded = True
        self.error = None
        return self

    # ------------------------------------------------------------- accessors
    def logical_root(self):
        """The dict the UI edits (strips the outer LuaDataStore wrapper)."""
        if self.wrapper:
            return self.tree[self.wrapper]
        return self.tree

    def phys(self, logical_path):
        return ((self.wrapper,) + tuple(logical_path)) if self.wrapper else tuple(logical_path)

    def get(self, logical_path):
        node = self.tree
        for k in self.phys(logical_path):
            node = node[k]
        return node

    def set(self, logical_path, value):
        keys = self.phys(logical_path)
        node = self.tree
        for k in keys[:-1]:
            node = node[k]
        node[keys[-1]] = value

    def parent_of(self, logical_path):
        keys = self.phys(logical_path)
        node = self.tree
        for k in keys[:-1]:
            node = node[k]
        return node, keys[-1]

    # ----------------------------------------------------------------- diff
    def is_dirty(self):
        return self.tree != self.orig_tree

    def changes(self):
        out = []
        _diff(self.orig_tree, self.tree, (), out)
        return out

    # ---------------------------------------------------------------- build
    def build(self, allow_rewrite=True):
        """Return (new_file_bytes, mode_text).  Raises on verification errors."""
        if self.spec.kind == 'rlt':
            blob = cf.render_text(self.tree).encode('utf-8')
            if cf.parse_text(blob.decode('utf-8')) != self.tree:
                raise RuntimeError('%s：文本渲染回读不一致，已中止' % self.spec.name)
            return blob, '文本重写'

        if _shape_equal(self.orig_tree, self.tree):
            patched = self._patch_plain()
            if patched is not None:
                blob = self._wrap_binary(patched)
                self._verify(blob)
                return blob, '最小改动（仅替换数值字节）'

        if not allow_rewrite:
            raise RuntimeError('%s：结构有变化，需要完整重写' % self.spec.name)
        plain = cf.serialize_binary(self.tree, self.parsed)
        blob = self._wrap_binary(plain)
        self._verify(blob)
        return blob, '完整重写'

    def _wrap_binary(self, plain):
        if self.spec.kind == 'rlc':
            return crypto.encrypt_rlc(plain, self.steamid)
        return plain

    def _patch_plain(self):
        """Patch only the 8-byte payloads of changed numbers, keeping the rest."""
        if self.parsed is None:
            return None
        out = bytearray(self.plain)
        changed = False
        for path, (off, ln) in self.parsed.spans.items():
            logical = path[1:] if self.wrapper and path and path[0] == self.wrapper else path
            try:
                new = self.get(logical)
            except (KeyError, TypeError):
                return None
            old = self.parsed.nums.get(path)
            if new == old:
                continue
            if isinstance(new, bool) or not isinstance(new, (int, float)):
                return None
            kind = self.parsed.kinds.get(path, 'int')
            sub = self.parsed.subs.get(path, 0)
            out[off:off + ln] = cf._pack_num(new, kind, sub)[1:]
            changed = True
        return bytes(out) if changed or self.plain else None

    def _verify(self, blob):
        if self.spec.kind == 'rlc':
            plain, _k, _iv = crypto.decrypt_rlc(blob, self.steamid)
        else:
            plain = blob
        header_len = 5 if self.spec.kind == 'rlc' else 1
        got = cf.parse_binary(plain, header_len).tree
        if got != self.tree:
            raise RuntimeError('%s：写回回读校验失败（数据会不一致），已中止' % self.spec.name)


# ---------------------------------------------------------------- helpers
def _shape_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        if list(a) != list(b):
            return False
        return all(_shape_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_shape_equal(x, y) for x, y in zip(a, b))
    return True


def _diff(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a:
            if k not in b:
                out.append((path + (k,), a[k], '<已删除>'))
            else:
                _diff(a[k], b[k], path + (k,), out)
        for k in b:
            if k not in a:
                out.append((path + (k,), '<新增>', b[k]))
        return
    if isinstance(a, list) and isinstance(b, list):
        for i in range(max(len(a), len(b))):
            x = a[i] if i < len(a) else '<新增>'
            y = b[i] if i < len(b) else '<已删除>'
            _diff(x, y, path + (i,), out) if isinstance(x, (dict, list)) and isinstance(y, type(x)) \
                else out.append((path + (i,), x, y))
        return
    if a != b:
        out.append((path, a, b))


def load_user_files(user, specs, steamid=None):
    """Load every existing datastore file of a user; returns {name: DatastoreFile}."""
    docs = {}
    sid = steamid or user.steamid
    for spec in specs:
        p = os.path.join(str(user.datastore), spec.name)
        if not os.path.isfile(p):
            continue
        doc = DatastoreFile(p, spec, sid)
        try:
            doc.load()
        except Exception as e:                       # keep the error for the UI
            doc.error = str(e)
        docs[spec.name] = doc
    return docs
