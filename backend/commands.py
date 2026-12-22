"""集中构造远程 shell 命令。

所有进入远程 shell 的用户输入都必须经过本模块：先做白名单/类型校验，
再用 shlex.quote 引用，避免命令注入。调用方应捕获 ValueError 转成 400。
仅使用 Python 标准库，不引入新依赖。
"""
import re
import shlex

SAFE_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.\-]*$')
SAFE_PATH = re.compile(r'^[A-Za-z0-9_./\-][A-Za-z0-9_./\-]*$')
MAX_LINES = 1000
MIN_LINES = 1

EXISTS_TOKEN = '__ZTAIL_EXISTS__'
MISSING_TOKEN = '__ZTAIL_MISSING__'


def quote(value):
    """引用任意字符串，使其作为单个 shell 参数。"""
    return shlex.quote(str(value))


def valid_name(value, label='name'):
    """校验容器名 / 命名空间 / Pod 名等标识符。"""
    text = str(value or '')
    if not SAFE_NAME.match(text) or len(text) > 253:
        raise ValueError('非法的%s: %r' % (label, text))
    return text


def valid_path(value, label='path'):
    """校验文件路径，禁止空白字符、shell 元字符与过深路径。"""
    text = str(value or '')
    if not text or len(text) > 4096:
        raise ValueError('非法的%s' % label)
    if not SAFE_PATH.match(text) or '..' in text:
        raise ValueError('非法的%s: %r' % (label, text))
    return text


def valid_lines(value, default=100):
    """把行数收敛到 1..MAX_LINES 的整数。"""
    try:
        lines = int(value)
    except (TypeError, ValueError):
        lines = default
    if lines < MIN_LINES:
        lines = MIN_LINES
    if lines > MAX_LINES:
        lines = MAX_LINES
    return lines


def list_files(path):
    return 'ls -la -- %s' % quote(valid_path(path))


def file_exists(path):
    return "test -f %s && echo '%s' || echo '%s'" % (
        quote(valid_path(path)), EXISTS_TOKEN, MISSING_TOKEN)


def file_size(path):
    q = quote(valid_path(path))
    return 'stat -c%%s %s 2>/dev/null || stat -f%%z %s 2>/dev/null' % (q, q)


def file_mime(path):
    return 'file -b --mime-type -- %s' % quote(valid_path(path))


def tail_file(path, lines=100):
    return 'tail -n %d -f -- %s' % (valid_lines(lines), quote(valid_path(path)))


def docker_containers():
    return "docker ps -a --format '{{.Names}}|{{.ID}}|{{.Status}}|{{.Image}}'"


def docker_inspect(name):
    return "docker inspect -f '{{.State.Status}}' %s" % quote(valid_name(name, '容器名'))


def docker_logs(name, lines=100, follow=True):
    flag = '-f ' if follow else ''
    return 'docker logs %s--tail=%d %s' % (flag, valid_lines(lines), quote(valid_name(name, '容器名')))


def podman_containers():
    return "podman ps --format 'table {{.Names}}|{{.ID}}|{{.Status}}|{{.Image}}'"


def podman_inspect(name):
    return "podman inspect -f '{{.State.Status}}' %s" % quote(valid_name(name, '容器名'))


def podman_logs(name, lines=100, follow=True):
    flag = '-f ' if follow else ''
    return 'podman logs %s--tail=%d %s' % (flag, valid_lines(lines), quote(valid_name(name, '容器名')))


def k8s_namespaces():
    return "kubectl get namespaces -o jsonpath='{.items[*].metadata.name}'"


def k8s_pods(namespace):
    return 'kubectl -n %s get pods --no-headers' % quote(valid_name(namespace, '命名空间'))


def k8s_pod_phase(namespace, pod):
    return "kubectl -n %s get pod %s -o jsonpath='{.status.phase}'" % (
        quote(valid_name(namespace, '命名空间')), quote(valid_name(pod, 'Pod 名')))


def k8s_logs(namespace, pod, lines=100, follow=True, previous=False):
    flag = '-f ' if follow else ''
    prev = '--previous ' if previous else ''
    return 'kubectl -n %s logs %s%s--tail=%d %s' % (
        quote(valid_name(namespace, '命名空间')), flag, prev,
        valid_lines(lines), quote(valid_name(pod, 'Pod 名')))


def docker_ps_filter(name):
    return "docker ps -a --filter name=%s --format '{{.Status}}'" % quote(
        valid_name(name, '容器名'))
