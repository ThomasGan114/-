"""
测试公共配置：把 backend 目录加入 sys.path，并切到 backend 作为工作目录
（项目里不少路径是相对工作目录的，比如 static/uploads、data/messages）
"""
import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.chdir(BACKEND_DIR)
