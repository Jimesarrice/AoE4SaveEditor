"""CityHash64 (reference implementation, messages <= 32 bytes).

The AoE4 datastore key derivation hashes the player's SteamID64 string, which is
17 characters, so only the short-message paths are implemented.
"""
M64 = (1 << 64) - 1
_k0 = 0xC3A5C85C97CB3127
_k1 = 0xB492B66FBE98F273
_k2 = 0x9AE16A3B2F90404F


def _rot(v, s):
    v &= M64
    return ((v >> s) | (v << (64 - s))) & M64 if s else v


def _f64(b, i):
    return int.from_bytes(b[i:i + 8], 'little')


def _f32(b, i):
    return int.from_bytes(b[i:i + 4], 'little')


def _hash16(u, v, mul):
    a = ((u ^ v) * mul) & M64
    a ^= a >> 47
    b = ((v ^ a) * mul) & M64
    b ^= b >> 47
    return (b * mul) & M64


def cityhash64(data):
    """Return CityHash64(data) as an int. data: bytes, len(data) <= 32."""
    if isinstance(data, str):
        data = data.encode('utf-8')
    n = len(data)
    if n <= 16:
        if n >= 8:
            mul = (_k2 + n * 2) & M64
            a = (_f64(data, 0) + _k2) & M64
            b = _f64(data, n - 8)
            c = (_rot(b, 37) * mul + a) & M64
            d = ((_rot(a, 25) + b) * mul) & M64
            return _hash16(c, d, mul)
        if n >= 4:
            mul = (_k2 + n * 2) & M64
            a = _f32(data, 0)
            return _hash16((n + (a << 3)) & M64, _f32(data, n - 4), mul)
        if n:
            a, b, c = data[0], data[n >> 1], data[n - 1]
            y = (a + (b << 8)) & 0xFFFFFFFF
            z = (n + (c << 2)) & 0xFFFFFFFF
            sh = ((y * _k2) ^ (z * _k0)) & M64
            return ((sh ^ (sh >> 47)) * _k2) & M64
        return _k2
    if n <= 32:
        mul = (_k2 + n * 2) & M64
        a = (_f64(data, 0) * _k1) & M64
        b = _f64(data, 8)
        c = (_f64(data, n - 8) * mul) & M64
        d = (_f64(data, n - 16) * _k2) & M64
        return _hash16((_rot((a + b) & M64, 43) + _rot(c, 30) + d) & M64,
                       (a + _rot((b + _k2) & M64, 18) + c) & M64, mul)
    raise ValueError('cityhash64: only <=32 byte inputs are needed for AoE4 saves')
