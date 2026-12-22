#!/usr/bin/env python3
"""Docker 容器列表手工自测（参数同 test_ssh.py，全部来自环境变量）。"""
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
        for item in conn.get_docker_containers():
            print(item)
    finally:
        conn.disconnect()

if __name__ == '__main__':
    main()
