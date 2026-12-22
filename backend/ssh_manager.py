import paramiko
import asyncio
import threading
import queue
from typing import Optional, Dict, List
import io
import time
import commands as cmd
from crypto import decrypt
import host_keys

class SSHConnection:
    def __init__(self, host: str, port: int, username: str, password: str = None, private_key: str = None):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.private_key = private_key
        self.client: Optional[paramiko.SSHClient] = None
        self.active_channels: Dict[str, paramiko.Channel] = {}
        
    def connect(self):
        """建立SSH连接"""
        try:
            self.client = paramiko.SSHClient()
            # 系统 known_hosts + 应用自己的 known_hosts；首次连接自动记录主机密钥
            # （accept-new / TOFU），之后严格校验，密钥变更直接拒绝，避免 MITM。
            host_keys.configure_host_keys(self.client)
            
            connect_kwargs = {
                'hostname': self.host,
                'port': self.port,
                'username': self.username,
                'timeout': 10
            }
            
            if self.password:
                connect_kwargs['password'] = decrypt(self.password)
            elif self.private_key:
                key = paramiko.RSAKey.from_private_key(io.StringIO(decrypt(self.private_key)))
                connect_kwargs['pkey'] = key
            
            self.client.connect(**connect_kwargs)
            return True
        except paramiko.BadHostKeyException as e:
            print("主机密钥变更，拒绝连接（疑似中间人攻击或目标机重装）: %s" % e)
            print("如确认合法，请从 %s 删除该主机记录后重试"
                  % host_keys.get_known_hosts_path())
            return False
        except Exception as e:
            print("SSH连接失败: %s" % e)
            return False
    
    def disconnect(self):
        """断开SSH连接"""
        for channel in self.active_channels.values():
            try:
                channel.close()
            except:
                pass
        if self.client:
            self.client.close()
    
    def execute_command(self, command: str, timeout: int = 30):
        """执行命令并返回输出"""
        try:
            stdin, stdout, stderr = self.client.exec_command(command, timeout=timeout)
            output = stdout.read().decode('utf-8', errors='ignore')
            error = stderr.read().decode('utf-8', errors='ignore')
            return output, error
        except Exception as e:
            return None, str(e)
    
    def get_docker_containers(self):
        """获取Docker容器列表"""
        # 使用更简单的命令格式
        command = cmd.docker_containers()
        output, error = self.execute_command(command)
        print(f"Docker 命令输出: {output}")  # 调试输出
        print(f"Docker 命令错误: {error}")  # 调试输出
        
        if output:
            containers = []
            lines = output.strip().split('\n')
            for line in lines:
                if line.strip():
                    parts = line.split('|')
                    if len(parts) >= 4:
                        # 排除 k8s 容器（通常名称包含 k8s_）
                        if 'k8s_' not in parts[0]:
                            containers.append({
                                'name': parts[0],
                                'id': parts[1],
                                'status': parts[2],
                                'image': parts[3]
                            })
            print(f"解析到的容器: {containers}")  # 调试输出
            return containers
        return []
    
    def get_podman_containers(self):
        """获取Podman容器列表"""
        command = cmd.podman_containers()
        output, error = self.execute_command(command)
        if output:
            lines = output.strip().split('\n')
            containers = []
            for line in lines[1:]:
                if line.strip():
                    parts = line.split('|')
                    if len(parts) >= 2:
                        containers.append({
                            'name': parts[0],
                            'id': parts[1],
                            'status': parts[2] if len(parts) > 2 else '',
                            'image': parts[3] if len(parts) > 3 else ''
                        })
            return containers
        return []
    
    def get_k8s_namespaces(self):
        """获取K8s命名空间"""
        command = cmd.k8s_namespaces()
        output, error = self.execute_command(command)
        if output:
            return output.strip().split()
        return ['default']
    
    def get_k8s_pods(self, namespace='default'):
        """获取K8s Pod列表（包含状态和年龄）"""
        # 使用默认格式，kubectl 会自动显示友好的 AGE（如 5d, 2h, 30m）
        command = cmd.k8s_pods(namespace)
        output, error = self.execute_command(command)
        
        pods = []
        if output:
            lines = output.strip().split('\n')
            for line in lines:
                if line.strip():
                    parts = line.split()
                    # kubectl get pods 默认输出: NAME READY STATUS RESTARTS AGE
                    if len(parts) >= 5:
                        pods.append({
                            'name': parts[0],
                            'status': parts[2],  # STATUS 列
                            'age': parts[4]      # AGE 列（已经是友好格式，如 13d, 2h, 5m）
                        })
                    elif len(parts) >= 3:
                        pods.append({
                            'name': parts[0],
                            'status': parts[2] if len(parts) > 2 else 'Unknown',
                            'age': parts[4] if len(parts) > 4 else '-'
                        })
        return pods
    
    def tail_log(self, log_path: str, lines: int = 100, channel_id: str = None):
        """实时跟踪文件日志"""
        # 使用 tail -f 命令，并确保使用正确的参数
        command = cmd.tail_file(log_path, lines)
        print(f"执行命令: {command}")
        return self._tail_command(command, channel_id)
    
    def tail_docker_logs(self, container_name: str, lines: int = 100, channel_id: str = None):
        """查看Docker日志（带性能分析）"""
        start_total = time.time()
        
        print(f"\n========== 性能分析开始 ==========")
        print(f"容器: {container_name}, 行数: {lines}")
        
        # 1. 检查容器状态
        start = time.time()
        status_cmd = cmd.docker_inspect(container_name)
        status_output, _ = self.execute_command(status_cmd)
        status = status_output.strip() if status_output else ''
        elapsed = (time.time() - start) * 1000
        print(f"[1] 检查容器状态: {elapsed:.2f}ms, 状态: {status}")
        
        # 2. 测试简单命令
        start = time.time()
        test_cmd = cmd.docker_ps_filter(container_name)
        test_output, _ = self.execute_command(test_cmd)
        elapsed = (time.time() - start) * 1000
        print(f"[2] 测试 docker ps: {elapsed:.2f}ms")
        
        # 3. 测试 docker logs 命令
        start = time.time()
        follow = status not in ['exited', 'dead', 'created', 'stopped']
        command = cmd.docker_logs(container_name, lines, follow=follow)
        
        print(f"[3] 准备执行命令: {command}")
        elapsed = (time.time() - start) * 1000
        print(f"[3] 命令准备耗时: {elapsed:.2f}ms")
        
        # 4. 执行命令并返回 channel
        start = time.time()
        result = self._tail_command(command, channel_id)
        elapsed = (time.time() - start) * 1000
        print(f"[4] 创建 channel 耗时: {elapsed:.2f}ms")
        
        total = (time.time() - start_total) * 1000
        print(f"========== 总耗时: {total:.2f}ms ==========\n")
        
        return result

    
    def tail_podman_logs(self, container_name: str, lines: int = 100, channel_id: str = None):
        """实时跟踪Podman日志（支持已停止的容器）"""
        # 检查容器状态
        status_cmd = cmd.podman_inspect(container_name)
        status_output, _ = self.execute_command(status_cmd)
        status = status_output.strip() if status_output else ''
        
        follow = status not in ['exited', 'stopped']
        command = cmd.podman_logs(container_name, lines, follow=follow)
        
        return self._tail_command(command, channel_id)
    
    def tail_k8s_logs(self, namespace: str, pod_name: str, lines: int = 100, channel_id: str = None):
        """查看K8s日志（支持已停止的Pod）"""
        # K8s 可以使用 --previous 查看已停止容器的日志
        # 先检查 Pod 状态
        status_cmd = cmd.k8s_pod_phase(namespace, pod_name)
        status_output, _ = self.execute_command(status_cmd)
        status = status_output.strip() if status_output else ''
        
        stopped = status in ['Failed', 'Succeeded']
        command = cmd.k8s_logs(namespace, pod_name, lines,
                                follow=not stopped, previous=stopped)
        
        return self._tail_command(command, channel_id)
    
    def _tail_command(self, command: str, channel_id: str = None):
        """执行tail命令并返回channel"""
        try:
            print(f"执行命令: {command}")
            channel = self.client.get_transport().open_session()
            # 设置更大的窗口大小以获得更好的性能
            channel.get_pty()
            channel.exec_command(command)
            
            if channel_id:
                self.active_channels[channel_id] = channel
            
            return channel
        except Exception as e:
            print(f"执行命令失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def download_file(self, file_path: str):
        """下载完整文件"""
        try:
            sftp = self.client.open_sftp()
            remote_file = sftp.open(file_path, 'r')
            content = remote_file.read().decode('utf-8', errors='ignore')
            remote_file.close()
            sftp.close()
            return content
        except Exception as e:
            return None


    def is_text_file(self, file_path: str) -> bool:
        """检测文件是否为文本文件"""
        try:
            # 使用 file 命令检测文件类型
            command = cmd.file_mime(file_path)
            output, error = self.execute_command(command)
            
            if output:
                mime_type = output.strip()
                # 文本文件的 MIME 类型
                text_types = [
                    'text/plain',
                    'text/x-log',
                    'text/x-shellscript',
                    'text/x-python',
                    'text/x-c',
                    'application/json',
                    'application/xml',
                    'text/x-yaml',
                    'text/x-properties',
                    'inode/x-empty'  # 空文件
                ]
                
                # 检查是否是文本类型
                for text_type in text_types:
                    if text_type in mime_type:
                        return True
                
                # 如果 MIME 类型以 text/ 开头，也是文本文件
                if mime_type.startswith('text/'):
                    return True
                
                # 如果不是文本文件
                print(f"文件 {file_path} 不是文本文件，MIME类型: {mime_type}")
                return False
                
        except Exception as e:
            print(f"检测文件类型失败: {e}")
            return False
        
        return False
    
    def get_file_size(self, file_path: str) -> int:
        """获取文件大小（字节）"""
        try:
            command = cmd.file_size(file_path)
            output, error = self.execute_command(command)
            if output and output.strip().isdigit():
                return int(output.strip())
        except Exception as e:
            print(f"获取文件大小失败: {e}")
        return 0


class SSHManager:
    _instances = {}
    
    @classmethod
    def get_connection(cls, host_id: int, host_config: dict):
        """获取或创建SSH连接"""
        if host_id not in cls._instances:
            conn = SSHConnection(
                host=host_config['host'],
                port=host_config['port'],
                username=host_config['username'],
                password=host_config.get('password'),
                private_key=host_config.get('private_key')
            )
            if conn.connect():
                cls._instances[host_id] = conn
            else:
                return None
        return cls._instances[host_id]
    
    @classmethod
    def close_connection(cls, host_id: int):
        """关闭SSH连接"""
        if host_id in cls._instances:
            cls._instances[host_id].disconnect()
            del cls._instances[host_id]