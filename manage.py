#!/usr/bin/env python
"""Django 命令行管理入口。默认使用 MySQL 正式配置；
演示模式（SQLite）请设置环境变量 DJANGO_SETTINGS_MODULE=campus.settings_test。"""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "campus.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "无法导入 Django，请先安装依赖：pip install -r requirements.txt"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
