#!/usr/bin/env python3
"""SSH 连通性手工自测。

连接参数全部来自环境变量，禁止把地址/账号/密码写进仓库。
用法:
  export ZTAIL_TEST_HOST=... ZTAIL_TEST_USER=... ZTAIL_TEST_PASSWORD=...
  python test_ssh.py
"""
import os
from ssh_manager import SSHConnection

def main():
    host = os.environ.get('ZTAIL_TEST_HOST')
    user = os.environ.get('ZTAIL_TEST_USER')
    if not host or not user:
        print('请先设置 ZTAIL_TEST_HOST / ZTAIL_TEST_USER（以及密码或私钥）')
        return
    conn = SSHConnection(
        host=host,
        port=int(os.environ.get('ZTAIL_TEST_PORT', '22')),
        username=user,
        password=os.environ.get('ZTAIL_TEST_PASSWORD'),
        private_key=os.environ.get('ZTAIL_TEST_PRIVATE_KEY'),
    )
    if not conn.connect():
        print('连接失败')
        return
    try:
        output, error = conn.execute_command('echo ztailog-ok')
        print('输出:', output.strip())
        print('错误:', error.strip())
    finally:
        conn.disconnect()

if __name__ == '__main__':
    main()
