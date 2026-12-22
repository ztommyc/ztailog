#!/usr/bin/env python3
"""数据库迁移：补齐字段、索引，并把历史明文凭证升级为密文。

用法:
    python migrate_db.py                    # 只补字段/索引
    python migrate_db.py --encrypt           # 额外加密既有明文密码/私钥
"""
import os
import sqlite3
import sys

from crypto import PREFIX, encrypt


def db_file():
    return os.path.join(os.path.dirname(__file__), 'ztailog.db')


def migrate(path=None):
    path = path or db_file()
    if not os.path.exists(path):
        print("数据库不存在，请先启动应用")
        return

    conn = sqlite3.connect(path)
    cursor = conn.cursor()
    tables = ['ssh_hosts', 'log_configs', 'log_path_history']

    for table in tables:
        try:
            cursor.execute("ALTER TABLE %s ADD COLUMN is_deleted INTEGER DEFAULT 0" % table)
            print("已添加 %s.is_deleted 字段" % table)
        except sqlite3.OperationalError as e:
            if 'duplicate column name' not in str(e):
                print("添加 %s.is_deleted 失败: %s" % (table, e))

        try:
            cursor.execute("ALTER TABLE %s ADD COLUMN deleted_at TIMESTAMP" % table)
            print("已添加 %s.deleted_at 字段" % table)
        except sqlite3.OperationalError as e:
            if 'duplicate column name' not in str(e):
                print("添加 %s.deleted_at 失败: %s" % (table, e))

        try:
            cursor.execute("CREATE INDEX idx_%s_is_deleted ON %s(is_deleted)" % (table, table))
            print("已创建 %s 索引" % table)
        except sqlite3.OperationalError as e:
            if 'already exists' not in str(e):
                print("创建 %s 索引失败: %s" % (table, e))

    conn.commit()
    conn.close()
    print("数据库迁移完成")


def encrypt_credentials(path=None):
    path = path or db_file()
    if not os.path.exists(path):
        print("数据库不存在，请先启动应用")
        return
    conn = sqlite3.connect(path)
    cursor = conn.cursor()
    count = 0
    for column in ('password', 'private_key'):
        cursor.execute("SELECT id, %s FROM ssh_hosts WHERE %s IS NOT NULL AND %s != ''"
                       % (column, column, column))
        for row_id, value in cursor.fetchall():
            if isinstance(value, str) and value.startswith(PREFIX):
                continue
            cursor.execute("UPDATE ssh_hosts SET %s = ? WHERE id = ?" % column,
                           (encrypt(value), row_id))
            count += 1
    conn.commit()
    conn.close()
    print("已加密 %d 条历史凭证" % count)


if __name__ == "__main__":
    migrate()
    if '--encrypt' in sys.argv:
        encrypt_credentials()
