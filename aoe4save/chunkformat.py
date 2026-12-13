"""Reader/writer for the two AoE4 "LuaDataStore" on-disk encodings.

1) Text form  (.rlt)  - a plain Lua table, CRLF, tab indented:

       LuaDataStore =  \r\n{\r\n\tcampaign =  \r\n\t{\r\n\t\tabbasid = true,\r\n...

2) Chunk stream (.rld / decrypted .rlc) - little endian `tag(u32) + payload`:

       tag 4  string : u32 length + bytes
       tag 3  number : u8 subtype + 8 raw bytes
       tag 5  table  : u32 x, x==0 -> open a table body, x==1 -> + u32 id
       tag 0  close  : u8 flag

   Table bodies are written breadth-first.  Body #1 is the root; a key whose
   value is a table is written as `key + tag5/1 + id`, and the body with that id
   is appended later in the stream.  Nested structure is therefore carried by
   the ids, not by nesting in the byte stream.

The parser records, for every scalar leaf, the byte span and the raw payload in
the decrypted plaintext, so unedited values can be written back byte-for-byte
("minimal patch" mode).
"""
import math
import struct
from dataclasses import dataclass, field

TAG_CLOSE = 0
TAG_NUM = 3
TAG_STR = 4
TAG_OPEN = 5

# ---------------------------------------------------------------------------
#                              binary chunk stream
# ---------------------------------------------------------------------------


@dataclass
class Body:
    index: int
    tokens: list = field(default_factory=list)
    entries: list = field(default_factory=list)


@dataclass
class Parsed:
    tree: dict = None
    kinds: dict = None          # path -> table|int|float|str|bool
    spans: dict = None          # path -> (offset, length) inside plaintext
    raws: dict = None           # path -> original payload bytes
    subs: dict = None           # path -> number subtype byte
    body_ids: dict = None       # path -> table body id
    nums: dict = None           # path -> python value
    header: bytes = b''
    trailer: bytes = b''
    version: int = 0
    body_count: int = 0
    plain_len: int = 0
    notes: list = field(default_factory=list)


def _u32(b, p):
    return struct.unpack_from('<I', b, p)[0]


def _decode_num(raw, sub):
    """Return (value, kind) for an 8-byte payload.

    subtype 1 is used by the trailer for plain integers.  subtype 0 is used for
    both integers and IEEE754 doubles in the files shipped so far, so fall back
    to a plausibility test and let the caller fix up ambiguous zeros."""
    if sub == 1:
        return struct.unpack('<q', raw)[0], 'int'
    f = struct.unpack('<d', raw)[0]
    if math.isfinite(f) and (f == 0.0 or 1e-6 <= abs(f) < 1e15):
        if f == int(f) and abs(f) < 2 ** 53:
            return int(f), 'float'
        return f, 'float'
    return struct.unpack('<q', raw)[0], 'int'


def parse_binary(plain, header_len):
    """Parse decrypted plaintext into a tree plus per-leaf metadata."""
    n = len(plain)
    header = plain[:header_len]
    version = plain[header_len - 1] if header_len else 0
    p = header_len
    bodies, stack = [], []
    body_end = None
    while p + 4 <= n:
        tag = _u32(plain, p)
        if tag == TAG_STR:
            ln = _u32(plain, p + 4)
            if p + 8 + ln > n:
                break
            tok = ('str', plain[p + 8:p + 8 + ln].decode('latin1'),
                   (p + 8, ln), plain[p + 8:p + 8 + ln])
            p += 8 + ln
        elif tag == TAG_NUM:
            if p + 13 > n:
                break
            raw = plain[p + 5:p + 13]
            tok = ('num', None, (p + 5, 8), raw, plain[p + 4])
            p += 13
        elif tag == TAG_OPEN:
            x = _u32(plain, p + 4)
            if x == 1:
                tok = ('id', _u32(plain, p + 8), None, None)
                p += 12
            else:
                body = Body(len(bodies) + 1)
                bodies.append(body)
                stack.append(body)
                p += 8
                continue
        elif tag == TAG_CLOSE:
            p += 5
            if stack:
                stack.pop()
                if not stack:
                    body_end = p
            continue
        else:
            break
        if stack:
            stack[-1].tokens.append(tok)

    if not bodies:
        raise ValueError('没有解析到任何表体（不是有效的 LuaDataStore 二进制流）')
    if body_end is None:
        body_end = n
    trailer = plain[body_end:]

    # --- tokens -> entries (key/value pairs, or bare items) -----------------
    for body in bodies:
        t, i = body.tokens, 0
        while i < len(t):
            tok = t[i]
            if tok[0] == 'str' and i + 1 < len(t) and t[i + 1][0] == 'id':
                body.entries.append(('ref', tok[1], t[i + 1][1], tok[2], tok[3]))
                i += 2
            elif tok[0] == 'str' and i + 1 < len(t) and t[i + 1][0] == 'num':
                nt = t[i + 1]
                body.entries.append(('num', tok[1], nt, tok[2], tok[3]))
                i += 2
            elif tok[0] == 'str':
                body.entries.append(('item', None, tok[1], tok[2], tok[3]))
                i += 1
            elif tok[0] == 'num':
                body.entries.append(('item', None, None, None, None))
                i += 1
            else:
                i += 1

    # --- dominant number kind per body (zeros inherit it) -------------------
    def kind_of_raw(raw):
        v, k = _decode_num(raw, 0)
        if raw == b'\x00' * 8:
            return None
        return k

    file_kinds = {}
    for body in bodies:
        for e in body.entries:
            if e[0] == 'num':
                k = kind_of_raw(e[2][3])
                if k:
                    file_kinds[k] = file_kinds.get(k, 0) + 1
    file_kind = max(file_kinds, key=file_kinds.get) if file_kinds else 'int'

    parsed = Parsed(tree={}, kinds={}, spans={}, raws={}, subs={}, body_ids={},
                    nums={}, header=header, trailer=trailer, version=version,
                    body_count=len(bodies), plain_len=n)

    body_by_id = {b.index: b for b in bodies}
    visiting = set()

    def kind_for_body(body):
        counts = {}
        for e in body.entries:
            if e[0] == 'num':
                k = kind_of_raw(e[2][3])
                if k:
                    counts[k] = counts.get(k, 0) + 1
        return max(counts, key=counts.get) if counts else file_kind

    def materialise(bid, path):
        if bid in visiting:
            raise ValueError('表体引用出现环（id=%d），不是有效的存档' % bid)
        body = body_by_id.get(bid)
        if body is None:
            raise ValueError('引用了不存在的表体 id=%d' % bid)
        visiting.add(bid)
        parsed.body_ids[path] = bid
        parsed.kinds[path] = 'table'
        out = {}
        dom = kind_for_body(body)
        for e in body.entries:
            if e[0] == 'item':
                raise ValueError('遇到不支持的数组元素（表体 id=%d）' % bid)
            kind, key, payload, span, raw = e
            p = path + (key,)
            if kind == 'ref':
                out[key] = materialise(payload, p)
            else:
                nt = payload
                raw8 = nt[3]
                sub = nt[4]
                val, k = _decode_num(raw8, sub)
                if raw8 == b'\x00' * 8:
                    k = dom
                parsed.kinds[p] = k
                parsed.spans[p] = nt[2]
                parsed.raws[p] = raw8
                parsed.subs[p] = sub
                parsed.nums[p] = val
                out[key] = val
        visiting.discard(bid)
        return out

    parsed.tree = materialise(1, ())
    return parsed


def _pack_num(value, kind, sub):
    if kind == 'float' or isinstance(value, float):
        return bytes([sub]) + struct.pack('<d', float(value))
    return bytes([sub]) + struct.pack('<q', int(value))


def serialize_binary(tree, parsed):
    """Rebuild a chunk stream for `tree`, reusing original raw payloads.

    Bodies are emitted breadth-first and get ids in first-encounter order, which
    reproduces the game's own layout byte-for-byte for unedited saves."""
    out = bytearray(parsed.header)
    ids = {id(tree): 1}
    paths = {id(tree): ()}
    bodies = [tree]
    idx = 0
    while idx < len(bodies):
        body = bodies[idx]
        out += struct.pack('<II', TAG_OPEN, 0)
        _emit_body(out, body, paths[id(body)], parsed, ids, bodies, paths)
        out += struct.pack('<IB', TAG_CLOSE, 0)
        idx += 1
    out += parsed.trailer
    return bytes(out)


def _emit_body(out, body, path, parsed, ids, bodies, paths):
    for key, value in body.items():
        p = path + (key,)
        kb = str(key).encode('latin1')
        out += struct.pack('<II', TAG_STR, len(kb)) + kb
        if isinstance(value, dict):
            if id(value) not in ids:
                ids[id(value)] = len(bodies) + 1
                paths[id(value)] = p
                bodies.append(value)
            out += struct.pack('<III', TAG_OPEN, 1, ids[id(value)])
        elif isinstance(value, bool):
            raise ValueError('二进制存档不支持布尔字段：%s' % '.'.join(map(str, p)))
        elif isinstance(value, (int, float)):
            kind = parsed.kinds.get(p, 'int')
            sub = parsed.subs.get(p, 0)
            raw = parsed.raws.get(p)
            if raw is not None and parsed.nums.get(p) == value and type(value) is not bool:
                out += struct.pack('<I', TAG_NUM) + bytes([sub]) + raw
            else:
                out += struct.pack('<I', TAG_NUM) + _pack_num(value, kind, sub)
        elif isinstance(value, str):
            vb = value.encode('latin1')
            out += struct.pack('<II', TAG_STR, len(vb)) + vb
        else:
            raise ValueError('无法序列化的字段类型 %r（路径 %s）'
                             % (type(value).__name__, '.'.join(map(str, p))))


def kind_of(path, parsed):
    return parsed.kinds.get(path, 'int')


# ---------------------------------------------------------------------------
#                                 text form
# ---------------------------------------------------------------------------
def parse_text(text):
    """Parse the .rlt Lua-table dialect into plain Python values."""
    i, n = 0, len(text)

    def skip():
        nonlocal i
        while i < n and text[i] in ' \t\r\n':
            i += 1

    def value():
        nonlocal i
        skip()
        if i >= n:
            return None
        c = text[i]
        if c == '{':
            return table()
        if c in '"\'':
            return string(c)
        tok = []
        while i < n and (text[i].isalnum() or text[i] in '_.+-'):
            tok.append(text[i])
            i += 1
        s = ''.join(tok)
        if s in ('true', 'false'):
            return s == 'true'
        try:
            return int(s, 0)
        except ValueError:
            pass
        try:
            return float(s)
        except ValueError:
            return s

    def string(q):
        nonlocal i
        i += 1
        out = []
        while i < n and text[i] != q:
            if text[i] == '\\' and i + 1 < n:
                i += 1
                out.append({'n': '\n', 't': '\t', 'r': '\r'}.get(text[i], text[i]))
            else:
                out.append(text[i])
            i += 1
        i += 1
        return ''.join(out)

    def table():
        nonlocal i
        i += 1
        result, arr = {}, []
        while True:
            skip()
            if i >= n or text[i] == '}':
                i += 1
                break
            if text[i] == '[':
                i += 1
                skip()
                num = []
                while i < n and text[i].isdigit():
                    num.append(text[i])
                    i += 1
                skip()
                if i < n and text[i] == ']':
                    i += 1
                skip()
                if i < n and text[i] == '=':
                    i += 1
                v = value()
                if num:
                    k = int(''.join(num))
                    while len(arr) < k:
                        arr.append(None)
                    arr[k - 1] = v
                skip()
                if i < n and text[i] == ',':
                    i += 1
                continue
            c = text[i]
            if c in '"\'':
                key = string(c)
            else:
                tok = []
                while i < n and (text[i].isalnum() or text[i] == '_'):
                    tok.append(text[i])
                    i += 1
                key = ''.join(tok)
            skip()
            if i < n and text[i] == '=':
                i += 1
            result[key] = value()
            skip()
            if i < n and text[i] == ',':
                i += 1
        if not result and arr:
            return [x for x in arr if x is not None]
        return result

    skip()
    if i < n and text[i] != '{':                 # skip "Name =" prologue
        while i < n and text[i] not in '=':
            i += 1
        i += 1
    return value()


def _fmt_scalar(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, float):
        return '%.5f' % v
    if isinstance(v, int):
        return str(v)
    return '"%s"' % str(v).replace('\\', '\\\\').replace('"', '\\"')


def render_text(tree, root_name='LuaDataStore'):
    """Render a tree in exactly the style the game writes .rlt files."""
    lines = ['%s =  ' % root_name, '{']

    def rec(d, depth):
        pad = '\t' * depth
        items = d.items() if isinstance(d, dict) else enumerate(d)
        for k, v in items:
            key = ('[%d]' % (k + 1)) if isinstance(d, list) else k
            if isinstance(v, (dict, list)):
                lines.append('%s%s =  ' % (pad, key))
                lines.append('%s{' % pad)
                rec(v, depth + 1)
                lines.append('%s},' % pad)
            else:
                lines.append('%s%s = %s,' % (pad, key, _fmt_scalar(v)))

    rec(tree, 1)
    lines.append('}')
    return '\r\n'.join(lines) + '\r\n\r\n'
