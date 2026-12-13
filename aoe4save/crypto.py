"""AoE4 datastore (.rlc) encryption: AES-256-CBC with a SteamID64-derived key.

Scheme (reverse engineered and verified against real saves):

    key_material = CityHash64(str(steamid64)).to_bytes(8, "little")
                 + b"key was not right size\x00"          # 23-byte fixed tail
    key, iv      = EVP_BytesToKey(md=SHA1, salt=72 14 00 00 c9 28 00 00, count=4,
                                 klen=32, ivlen=16)
    plaintext    = AES-256-CBC-Decrypt(file)  minus PKCS#7 padding

The only variable is the player's SteamID64, which is the name of the save
folder, so the "encryption" is really tamper-friction, not secrecy.
"""
import hashlib

from .cityhash import cityhash64

KEY_TAIL = b"key was not right size\x00"      # 23 bytes
SALT = bytes.fromhex("72140000c9280000")      # 8-byte salt
KDF_ROUNDS = 4


# --------------------------------------------------------------------- AES
def _aes():
    try:
        from Crypto.Cipher import AES
        return AES
    except ImportError:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        return None


def aes_cbc_encrypt(key, iv, data):
    AES = _aes()
    if AES is not None:
        return AES.new(key, AES.MODE_CBC, iv).encrypt(data)
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return enc.update(data) + enc.finalize()


def aes_cbc_decrypt(key, iv, data):
    AES = _aes()
    if AES is not None:
        return AES.new(key, AES.MODE_CBC, iv).decrypt(data)
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    return dec.update(data) + dec.finalize()


# --------------------------------------------------------------------- KDF
def key_material(steamid64):
    raw = cityhash64(str(steamid64)).to_bytes(8, 'little')
    return raw + KEY_TAIL


def evp_bytestokey(material, klen=32, ivlen=16, count=KDF_ROUNDS, salt=SALT):
    """OpenSSL EVP_BytesToKey(md=SHA1, salt=salt, count=count)."""
    out, prev = b'', b''
    while len(out) < klen + ivlen:
        h = hashlib.sha1(prev + material + salt).digest()
        for _ in range(count - 1):
            h = hashlib.sha1(h).digest()
        out += h
        prev = h
    return out[:klen], out[klen:klen + ivlen]


def derive_key_iv(steamid64):
    return evp_bytestokey(key_material(steamid64))


# ------------------------------------------------------------- .rlc helpers
def decrypt_rlc(blob, steamid64):
    """Return (plaintext_without_padding, key, iv). Raises on bad padding."""
    if len(blob) % 16:
        raise ValueError('文件长度 %d 不是 16 的倍数，不是有效的 .rlc' % len(blob))
    key, iv = derive_key_iv(steamid64)
    pt = aes_cbc_decrypt(key, iv, blob)
    if not pt:
        raise ValueError('空文件')
    pad = pt[-1]
    if not (1 <= pad <= 16 and pt[-pad:] == bytes([pad]) * pad):
        raise ValueError('PKCS#7 填充校验失败：SteamID64 不正确或文件已损坏')
    return pt[:-pad], key, iv


def encrypt_rlc(plain, steamid64):
    """PKCS#7 pad + AES-256-CBC with the SteamID64-derived key/iv."""
    key, iv = derive_key_iv(steamid64)
    pad = 16 - (len(plain) % 16)
    padded = plain + bytes([pad]) * pad
    return aes_cbc_encrypt(key, iv, padded)
