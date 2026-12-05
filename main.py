# -*- coding: utf-8 -*-
"""Точка входа для сборки под Android.

python-for-android (а через него buildozer) запускает файл main.py из
папки приложения. Сама игра лежит в maze.py — здесь она только
импортируется, и ДО этого жёстко выставляется горизонтальная
ориентация экрана: телефон всегда в горизонтали, иначе играть нельзя.

На обычном компьютере (без Android) этот файл тоже работает: всё,
что связано с Android, молча пропускается.
"""

import os
import sys


def force_landscape():
    """Горизонтальная ориентация экрана.

    Вызывается ДО инициализации pygame — иначе окно успеет создаться
    в портретной ориентации.
    """
    try:
        from android import mActivity
        from jnius import autoclass
        ActivityInfo = autoclass('android.content.pm.ActivityInfo')
        mActivity.setRequestedOrientation(
            ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE)
    except Exception:
        pass          # не Android — ориентацию задаёт система


force_landscape()

# Папка с игрой — чтобы maze.py нашёл рядом свои файлы (sounds/, карты).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Импорт запускает игру; в конце maze.py сам вызывает sys.exit().
import maze  # noqa: E402,F401
