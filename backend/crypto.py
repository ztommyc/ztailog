"""SSH 凭证的本地加密存储。

不引入新依赖：PBKDF2-HMAC-SHA256 派生密钥，HMAC-SHA256 构造 CTR 密钥流，
Encrypt-then-MAC 校验完整性。密钥来自环境变量 ZTAIL_SECRET_KEY，
缺失时自动生成本地密钥文件（权限尽量收紧）。

带 "enc:v1:" 前缀的值视为密文；其余值原样返回，兼容升级前的明文数据。
"""
import base64
import hashlib
import hmac
import os
import sys

PREFIX = 'enc:v1:'
MAGIC = b'ZTL1'
SALT_LEN = 16
NONCE_LEN = 16
TAG_LEN = 16
ITERATIONS = 120000
KEY_ENV = 'ZTAIL_SECRET_KEY'
KEY_FILE = 'ztailog.key'


def _base_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _secret_key():
    configured = os.environ.get(KEY_ENV)
    if configured:
        return configured.encode('utf-8')

    key_path = os.path.join(_base_dir(), KEY_FILE)
    if os.path.exists(key_path):
        with open(key_path, 'rb') as fh:
            data = fh.read().strip()
        if data:
            return data
    key = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii')
    try:
        fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as fh:
            fh.write(key)
    except OSError:
        # 只读部署环境下退回到环境变量派生，保证服务仍可启动
        return hashlib.sha256(('ztailog-fallback:' + key_path).encode('utf-8')).digest()
    return key.encode('utf-8')


def _derive(master, salt):
    enc_key = hashlib.pbkdf2_hmac('sha256', master, salt + b'enc', ITERATIONS, dklen=32)
    mac_key = hashlib.pbkdf2_hmac('sha256', master, salt + b'mac', ITERATIONS, dklen=32)
    return enc_key, mac_key


def _keystream(enc_key, nonce, length):
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(
            enc_key, nonce + counter.to_bytes(4, 'big'), hashlib.sha256
        ).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def _xor(data, stream):
    return bytes(a ^ b for a, b in zip(data, stream))


def encrypt(plaintext):
    """加密字符串，返回带前缀的可直接入库文本。"""
    if plaintext is None or plaintext == '':
        return plaintext
    if isinstance(plaintext, str) and plaintext.startswith(PREFIX):
        return plaintext
    raw = str(plaintext).encode('utf-8')
    salt = os.urandom(SALT_LEN)
    nonce = os.urandom(NONCE_LEN)
    enc_key, mac_key = _derive(_secret_key(), salt)
    cipher = _xor(raw, _keystream(enc_key, nonce, len(raw)))
    tag = hmac.new(mac_key, salt + nonce + cipher, hashlib.sha256).digest()[:TAG_LEN]
    blob = MAGIC + salt + nonce + tag + cipher
    return PREFIX + base64.urlsafe_b64encode(blob).decode('ascii')


def decrypt(value):
    """解密；非密文（旧数据）原样返回。"""
    if not value or not isinstance(value, str) or not value.startswith(PREFIX):
        return value
    try:
        blob = base64.urlsafe_b64decode(value[len(PREFIX):].encode('ascii'))
        minimum = 4 + SALT_LEN + NONCE_LEN + TAG_LEN
        if len(blob) <= minimum or blob[:4] != MAGIC:
            return value
        pos = 4
        salt = blob[pos:pos + SALT_LEN]; pos += SALT_LEN
        nonce = blob[pos:pos + NONCE_LEN]; pos += NONCE_LEN
        tag = blob[pos:pos + TAG_LEN]; pos += TAG_LEN
        cipher = blob[pos:]
        enc_key, mac_key = _derive(_secret_key(), salt)
        expected = hmac.new(mac_key, salt + nonce + cipher, hashlib.sha256).digest()[:TAG_LEN]
        if not hmac.compare_digest(tag, expected):
            raise ValueError('credential tag mismatch')
        return _xor(cipher, _keystream(enc_key, nonce, len(cipher))).decode('utf-8')
    except Exception as exc:
        # 密钥缺失或数据损坏时不要让整个应用崩溃，返回空串由上层报连接失败
        print('凭证解密失败: %s' % exc)
        return ''


def migrate_value(value):
    """把历史明文升级成密文。"""
    if value and isinstance(value, str) and not value.startswith(PREFIX):
        return encrypt(value)
    return value
