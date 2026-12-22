"""应用级 known_hosts 管理：首次连接自动记录主机密钥，之后严格校验。

等价于 OpenSSH 的 StrictHostKeyChecking=accept-new：
- 首次遇到某主机时记录其公钥到应用自己的 known_hosts 并接受（无需手工 ssh）；
- 之后 paramiko 会拿该记录校验，密钥不一致直接抛 BadHostKeyException（防 MITM）；
- 不修改用户的 ~/.ssh/known_hosts，也不退回 AutoAddPolicy 的盲目信任。

可用 ZTAIL_KNOWN_HOSTS 指定路径；默认与 ztailog.db / ztailog.key 同目录。
"""
import os
import sys
import threading

try:
    import paramiko
    _PolicyBase = paramiko.MissingHostKeyPolicy
except ImportError:  # 允许在没有 paramiko 的环境里导入纯函数做测试
    paramiko = None
    _PolicyBase = object

KEY_FILE = 'known_hosts'
PATH_ENV = 'ZTAIL_KNOWN_HOSTS'
_LOCK = threading.Lock()


def _base_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_known_hosts_path():
    return os.environ.get(PATH_ENV) or os.path.join(_base_dir(), KEY_FILE)


def _load(path):
    keys = paramiko.HostKeys()
    try:
        keys.load(path)
    except (IOError, OSError):
        pass
    return keys


def configure_host_keys(client):
    """给 paramiko.SSHClient 装好系统 + 应用 known_hosts 与 TOFU 策略。"""
    path = get_known_hosts_path()
    client.load_system_host_keys()
    try:
        client.get_host_keys().load(path)
    except (IOError, OSError):
        pass
    client.set_missing_host_key_policy(TrustOnFirstUsePolicy(path))


class TrustOnFirstUsePolicy(_PolicyBase):
    """只在该主机完全没有记录时被调用，记录并持久化其公钥。"""

    def __init__(self, path=None):
        self.path = path or get_known_hosts_path()

    def missing_host_key(self, client, hostname, key):
        if paramiko is None:
            raise RuntimeError('paramiko 未安装')
        with _LOCK:
            # 每次重新读取最新文件再写，避免多线程首次握手时互相覆盖记录
            store = _load(self.path)
            existing = store.lookup(hostname)
            if existing and existing.get(key.get_name()) != key:
                # 正常流程下 paramiko 遇到密钥变更会直接抛 BadHostKeyException，
                # 这里再兜一层，避免任何情况下静默覆盖已信任的密钥。
                raise paramiko.SSHException(
                    '主机 %s 的密钥与 known_hosts 记录不一致，拒绝连接' % hostname)
            store.add(hostname, key.get_name(), key)
            try:
                store.save(self.path)
                try:
                    os.chmod(self.path, 0o600)
                except OSError:
                    pass
            except OSError as exc:
                print('主机密钥写入 %s 失败（本次连接仍可用）: %s' % (self.path, exc))
