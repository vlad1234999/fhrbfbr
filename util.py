"""Поиск файлов игры: рядом со скриптом, рядом с .exe или в текущей папке."""
import os
import sys


def resource_path(rel):
    bases = []
    try:
        bases.append(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        pass
    bases.append(os.path.dirname(os.path.abspath(sys.executable)))
    bases.append(os.getcwd())
    for b in bases:
        p = os.path.join(b, rel)
        if os.path.exists(p):
            return p
    return None
