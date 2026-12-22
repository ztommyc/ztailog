"""轻量会话认证：不引入新依赖，基于标准库 HMAC 签名的 HttpOnly cookie。

账号密码来自环境变量 ZTAIL_AUTH_USER / ZTAIL_AUTH_PASSWORD。
若未配置密码，启动时生成随机密码并打印到控制台，避免任何人以默认口令登录。
WebSocket 无法自定义 header，改用同源 cookie 做握手校验。
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time

try:
    from fastapi import HTTPException, Request
except ImportError:  # 允许在没有 fastapi 的环境里复用纯函数做单元测试
    HTTPException = None
    Request = None

COOKIE_NAME = 'ztailog_session'
SESSION_TTL = 8 * 60 * 60
USER_ENV = 'ZTAIL_AUTH_USER'
PASSWORD_ENV = 'ZTAIL_AUTH_PASSWORD'
GENERATED_PASSWORD = None


def _session_secret():
    configured = os.environ.get('ZTAIL_SESSION_SECRET')
    if configured:
        return configured.encode('utf-8')
    # 与凭证加密共用密钥材料，避免额外配置
    try:
        from crypto import _secret_key
        return _secret_key()
    except ImportError:
        return hashlib.sha256(b'ztailog-session').digest()


def init_credentials():
    """返回 (username, password)，必要时生成随机密码。"""
    global GENERATED_PASSWORD
    username = os.environ.get(USER_ENV) or 'admin'
    password = os.environ.get(PASSWORD_ENV)
    if password:
        return username, password
    if GENERATED_PASSWORD is None:
        GENERATED_PASSWORD = secrets.token_urlsafe(18)
        print('=' * 62)
        print('未设置 %s，已生成随机登录密码：' % PASSWORD_ENV)
        print('  账号: %s' % username)
        print('  密码: %s' % GENERATED_PASSWORD)
        print('建议设置环境变量 %s / %s 固定账号密码' % (USER_ENV, PASSWORD_ENV))
        print('=' * 62)
    return username, GENERATED_PASSWORD


def check_credentials(username, password):
    user, expected = init_credentials()
    return (hmac.compare_digest(str(username or ''), user)
            and hmac.compare_digest(str(password or ''), expected))


def _b64(data):
    return base64.urlsafe_b64encode(data).decode('ascii').rstrip('=')


def _unb64(text):
    return base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))


def session_token(username):
    payload = _b64(json.dumps({'u': username, 'exp': int(time.time()) + SESSION_TTL},
                              separators=(',', ':')).encode('utf-8'))
    sig = _b64(hmac.new(_session_secret(), payload.encode('ascii'), hashlib.sha256).digest())
    return payload + '.' + sig


def verify_session(token):
    if not token or '.' not in token:
        return None
    payload, sig = token.split('.', 1)
    expected = _b64(hmac.new(_session_secret(), payload.encode('ascii'), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(_unb64(payload).decode('utf-8'))
        if int(data.get('exp', 0)) < int(time.time()):
            return None
        return data.get('u')
    except Exception:
        return None


def cookie_options(secure=False):
    return {
        'key': COOKIE_NAME,
        'httponly': True,
        'samesite': 'lax',
        'secure': bool(secure or os.environ.get('ZTAIL_COOKIE_SECURE')),
        'max_age': SESSION_TTL,
        'path': '/',
    }


def require_auth(request: Request):
    """FastAPI 依赖：所有 /api 路由共用。

    必须显式注解为 Request，否则 FastAPI 会把无注解参数当成必填查询参数，
    导致所有受保护路由返回 422。
    """
    if HTTPException is None:
        raise RuntimeError('fastapi 未安装')
    user = verify_session(request.cookies.get(COOKIE_NAME))
    if not user:
        raise HTTPException(status_code=401, detail='未登录或会话已过期')
    return user


def ws_authenticated(websocket):
    """WebSocket 握手校验，返回是否已认证。"""
    try:
        return verify_session(websocket.cookies.get(COOKIE_NAME)) is not None
    except Exception:
        return False
