# -*- coding: utf-8 -*-
"""Генератор ресурсов сборки.

Всё, что попадает в APK, делается ОТСЮДА и только отсюда:

  1. Иконка и заставка рисуются НАСТОЯЩЕЙ декоративной дверью из кода
     игры (функция _build_decor_door_surfaces в maze.py) — тот же рисунок,
     те же цвета, та же дверь.
  2. Шесть «своих» звуков игры (шаг, лесенка, рычаг, кнопка, шаг зомби)
     генерируются ШТАТНЫМИ синтезаторами из maze.py и кладутся в папку
     sounds/ готовыми файлами .wav. На Android их незачем создавать в
     момент запуска: файлы уже лежат в сборке.
  3. Двенадцать «пользовательских» звуков (01…12) — это слоты, которые
     игра не генерирует: она просто ищет файлы, имя которых начинается
     с 01…12, в папке sounds/. Если файла нет — звука нет. Скрипт
     заполняет ТОЛЬКО пустые слоты (заглушками); слоты, куда игрок
     положил свои файлы, не трогаются.

Запуск:  python3 tools/make_assets.py
"""

import ast
import math
import os
import random
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import numpy as np
import pygame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'maze.py')
SOUNDS = os.path.join(ROOT, 'sounds')

# Размеры иконки. Дверь занимает ровно 5/6 высоты: её низ лежит на нижней
# грани, а до верхней грани не хватает 20% её собственной высоты.
ICON = 512
GAP_RATIO = 0.2

# Адаптивная иконка (Android 8+): холст 108dp, видимая область — центральные
# 66dp. Геометрия двери считается по ВИДИМОЙ области, чтобы маска
# лаунчера её не срезала.
ADAPTIVE = 432
ADAPTIVE_VISIBLE = 264

# Заставка при запуске.
PRESPLASH = (1280, 720)


# ─────────────────────────── разбор кода игры ───────────────────────────

def load_game_source():
    with open(SRC, 'r', encoding='utf-8') as f:
        src = f.read()
    return src, ast.parse(src, SRC)


GAME_SRC, GAME_TREE = load_game_source()


def game_func(name):
    """Исходный код функции из maze.py."""
    for node in ast.walk(GAME_TREE):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(GAME_SRC, node)
    raise KeyError('Функция не найдена в maze.py: ' + name)


def game_const(name):
    """Исходный код присваивания константы из maze.py."""
    for node in GAME_TREE.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return ast.get_source_segment(GAME_SRC, node)
    raise KeyError('Константа не найдена в maze.py: ' + name)


DOOR_CONSTS = [
    'DOOR_DECOR_H', 'DOOR_DECOR_W', 'DOOR_DECOR_FRAME',
    'DOOR_WOOD_C', 'DOOR_WOOD_DARK', 'DOOR_WOOD_FRAME',
    'DOOR_WOOD_EDGE', 'DOOR_HANDLE_C', 'DOOR_GAP_C',
]


def door_surface(pixels_per_unit):
    """Рисунок ЗАКРЫТОЙ декоративной двери игры нужного размера.

    Используется ровно тот код, что рисует дверь в игре.
    """
    ns = {'math': math, 'pygame': pygame}
    for name in DOOR_CONSTS:
        exec(game_const(name), ns)
    ns['PIXELS_PER_UNIT'] = float(pixels_per_unit)
    exec(game_func('_build_decor_door_surfaces'), ns)
    closed, _opened = ns['_build_decor_door_surfaces']()
    return closed


def door_pixels(height_px):
    """Пиксели на одну мировую единицу для нужной высоты двери."""
    ns = {}
    exec(game_const('DOOR_DECOR_H'), ns)
    return height_px / float(ns['DOOR_DECOR_H'])


# ─────────────────────────────── иконка ────────────────────────────────

def compose_icon(canvas_w, canvas_h, door_h, bottom_y, center_x):
    """Чёрный холст + дверь: низом на указанной линии, по центру по X."""
    surf = pygame.Surface((canvas_w, canvas_h))
    surf.fill((0, 0, 0))
    p = door_pixels(door_h)
    door = door_surface(p)
    w = door.get_width()
    h = door.get_height()
    x = int(round(center_x - w / 2.0))
    y = int(round(bottom_y - h))
    surf.blit(door, (x, y))
    return surf


def make_icons():
    # 1. Обычная иконка: дверь опирается на нижнюю грань квадрата.
    #    Не хватает до верхней грани 20% высоты двери => дверь = 5/6 высоты.
    door_h = ICON / (1.0 + GAP_RATIO)
    icon = compose_icon(ICON, ICON, door_h, ICON, ICON / 2.0)
    pygame.image.save(icon, os.path.join(ROOT, 'icon.png'))

    # 2. Адаптивная иконка (Android 8+). Видимая область — центральные
    #    66dp из 108dp; та же пропорция применяется к ней.
    vis = ADAPTIVE_VISIBLE
    a_door_h = vis / (1.0 + GAP_RATIO)
    a_center = (ADAPTIVE - vis) / 2.0 + vis / 2.0
    a_bottom = (ADAPTIVE - vis) / 2.0 + vis
    fg = compose_icon(ADAPTIVE, ADAPTIVE, a_door_h, a_bottom, a_center)
    pygame.image.save(fg, os.path.join(ROOT, 'icon_fg.png'))

    bg = pygame.Surface((ADAPTIVE, ADAPTIVE))
    bg.fill((0, 0, 0))
    pygame.image.save(bg, os.path.join(ROOT, 'icon_bg.png'))

    # 3. Заставка: та же дверь по центру чёрного экрана.
    w, h = PRESPLASH
    p_door_h = h * 0.60
    p = door_pixels(p_door_h)
    door = door_surface(p)
    splash = pygame.Surface((w, h))
    splash.fill((0, 0, 0))
    splash.blit(door, (int(w / 2 - door.get_width() / 2),
                       int(h / 2 - door.get_height() / 2)))
    pygame.image.save(splash, os.path.join(ROOT, 'presplash.png'))

    print('Иконки: icon.png (%d), icon_fg.png/icon_bg.png (%d), presplash.png (%dx%d)'
          % (ICON, ADAPTIVE, w, h))
    print('  высота двери в иконке: %d px из %d (не хватает %d px = %.1f%% высоты двери)'
          % (door_h, ICON, ICON - door_h, 100.0 * (ICON - door_h) / door_h))


# ──────────────────────── звуки, которые генерирует игра ────────────────

SYNTH_FUNCS = [
    '_lowpass', '_noise', '_decay', '_normalize', '_resonator',
    '_synth_step', '_synth_enemy_step', '_synth_ladder',
    '_synth_lever', '_synth_button', '_write_wav',
]


def synth_namespace():
    ns = {'math': math, 'random': random, 'os': os}
    exec(game_const('SOUND_RATE'), ns)
    # Тот же генератор случайных чисел с тем же зерном, что в игре:
    # звуки получаются ровно такими же, какими их делает сама игра.
    ns['_sound_rng'] = random.Random(20240501)
    for name in SYNTH_FUNCS:
        exec(game_func(name), ns)
    return ns


def make_game_sounds():
    if not os.path.isdir(SOUNDS):
        os.makedirs(SOUNDS)
    ns = synth_namespace()
    makers = [
        ('step',        lambda: ns['_synth_step']()),
        ('ladder_up',   lambda: ns['_synth_ladder'](True)),
        ('ladder_down', lambda: ns['_synth_ladder'](False)),
        ('lever',       lambda: ns['_synth_lever']()),
        ('button',      lambda: ns['_synth_button']()),
        ('enemy_step',  lambda: ns['_synth_enemy_step']()),
    ]
    for name, make in makers:
        path = os.path.join(SOUNDS, name + '.wav')
        ns['_write_wav'](path, make())
        print('Звук игры: %-14s %6d байт' % (name + '.wav',
                                            os.path.getsize(path)))


# ───────────────── «пользовательские» звуки 01…12 (заглушки) ─────────────

RATE = 22050


def _lowpass_np(x, cutoff):
    """Простой фильтр нижних частот — звуки должны быть глухими."""
    if cutoff <= 0:
        return x
    n = len(x)
    alpha = math.exp(-2.0 * math.pi * cutoff / RATE)
    b = (1.0 - alpha)
    # Однополюсный фильтр через lfilter (scipy нет — считаем вручную).
    y = np.empty(n)
    acc = 0.0
    for i in range(n):
        acc = b * x[i] + alpha * acc
        y[i] = acc
    return y


def _env(n, attack=0.02, release=0.4):
    t = np.arange(n) / float(RATE)
    e = np.ones(n)
    a = max(1, int(attack * RATE))
    e[:a] = np.linspace(0.0, 1.0, a)
    r = max(1, int(release * RATE))
    if r < n:
        e[n - r:] *= np.linspace(1.0, 0.0, r)
    return e


def _norm(x, peak=0.8):
    m = float(np.max(np.abs(x))) if len(x) else 0.0
    if m <= 0.0:
        return x
    return x * (peak / m)


def _zombie_alert(freq, dur=1.1, seed=1):
    """Низкий стон зомби — то, что слышно, когда враг заметил игрока."""
    rng = np.random.default_rng(seed)
    n = int(dur * RATE)
    t = np.arange(n) / float(RATE)
    wob = 1.0 + 0.06 * np.sin(2 * math.pi * 3.1 * t + rng.random() * 6.0)
    body = (np.sin(2 * math.pi * freq * wob * t) * 0.7 +
            np.sin(2 * math.pi * freq * 1.5 * t) * 0.25 +
            np.sin(2 * math.pi * freq * 0.5 * t) * 0.3)
    growl = rng.normal(0, 1, n) * 0.35
    x = body * _env(n, 0.08, 0.5) + growl * _env(n, 0.05, 0.6) * 0.35
    return _norm(_lowpass_np(x, 850.0))


def _strangle():
    """Удушение: влажный глухой удар и бульканье."""
    rng = np.random.default_rng(11)
    n = int(0.7 * RATE)
    t = np.arange(n) / float(RATE)
    hit = np.sin(2 * math.pi * 58.0 * t) * np.exp(-t / 0.07)
    wet = rng.normal(0, 1, n) * np.exp(-t / 0.16)
    x = hit * 0.9 + _lowpass_np(wet, 500.0) * 0.7
    return _norm(_lowpass_np(x, 1100.0))


def _defeat():
    """Поражение: тяжёлое падение вниз."""
    n = int(1.8 * RATE)
    t = np.arange(n) / float(RATE)
    f = 210.0 * np.exp(-t * 1.6) + 45.0
    x = np.sin(2 * math.pi * np.cumsum(f) / RATE) * _env(n, 0.05, 0.9)
    x += np.sin(2 * math.pi * np.cumsum(f * 0.5) / RATE) * 0.4 * _env(n, 0.05, 0.9)
    return _norm(_lowpass_np(x, 700.0))


def _victory():
    """Победа: низкий поднимающийся аккорд."""
    n = int(1.6 * RATE)
    t = np.arange(n) / float(RATE)
    x = np.zeros(n)
    for i, f in enumerate((110.0, 164.8, 220.0, 329.6)):
        start = i * 0.12
        k = max(1, int(start * RATE))
        seg = t[:n - k]
        tone = np.sin(2 * math.pi * f * seg) * 0.5
        x[k:] += tone * _env(len(tone), 0.05, 0.7)
    return _norm(_lowpass_np(x, 1600.0))


def _ambient():
    """Фоновый звук: длинный тёмный гул (игра крутит его по кругу)."""
    rng = np.random.default_rng(12)
    n = int(20.0 * RATE)
    t = np.arange(n) / float(RATE)
    lfo = 0.5 + 0.5 * np.sin(2 * math.pi * t / 20.0)
    f = 55.0 + 6.0 * lfo
    x = np.sin(2 * math.pi * np.cumsum(f) / RATE) * 0.6
    x += np.sin(2 * math.pi * np.cumsum(f * 1.5) / RATE) * 0.25
    x += rng.normal(0, 1, n) * 0.12
    # края равны, чтобы петля не щёлкала
    fade = int(0.5 * RATE)
    x[:fade] *= np.linspace(0, 1, fade)
    x[-fade:] *= np.linspace(1, 0, fade)
    return _norm(_lowpass_np(x, 620.0))


def write_wav(path, samples, rate=RATE):
    """Запись .wav (16 бит, моно) — тем же форматом, что у игры."""
    import struct
    import wave
    data = np.clip(np.asarray(samples, dtype=np.float64), -1.0, 1.0)
    frames = b''.join(struct.pack('<h', int(v * 32000)) for v in data)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)


USER_EXTS = ('.m4a', '.mp4', '.mp3', '.ogg', '.wav')


def slot_files(prefix):
    """Файлы, уже занятые слотом (имя начинается с prefix)."""
    out = []
    try:
        names = sorted(os.listdir(SOUNDS))
    except Exception:
        return out
    for n in names:
        low = n.lower()
        if low.startswith(prefix) and low.endswith(USER_EXTS):
            out.append(n)
    return out


def make_user_sounds():
    """Заполняет ПУСТЫЕ слоты 01…12 заглушками.

    Занятые слоты (где игрок уже положил свои файлы) не трогаются:
    чужие звуки не перезаписываются.
    """
    if not os.path.isdir(SOUNDS):
        os.makedirs(SOUNDS)
    made, skipped = [], []
    for i in range(8):
        prefix = '%02d' % (i + 1)
        if slot_files(prefix):
            skipped.append(prefix)
            continue
        freq = [55.0, 62.0, 70.0, 49.0, 58.0, 65.0, 45.0, 52.0][i]
        name = '%s_zombie_alert_%d.wav' % (prefix, i + 1)
        write_wav(os.path.join(SOUNDS, name), _zombie_alert(freq, seed=100 + i))
        made.append(name)
    for prefix, title, samples in (('09', 'strangle', _strangle()),
                                   ('10', 'defeat', _defeat()),
                                   ('11', 'victory', _victory()),
                                   ('12', 'ambient', _ambient())):
        if slot_files(prefix):
            skipped.append(prefix)
            continue
        name = '%s_%s.wav' % (prefix, title)
        write_wav(os.path.join(SOUNDS, name), samples)
        made.append(name)
    print('Заглушки созданы: %d (занятые слоты пропущены: %s)'
          % (len(made), ', '.join(skipped) if skipped else '—'))


# ────────────────────────────────── main ──────────────────────────────────

def main():
    pygame.init()
    make_icons()
    make_game_sounds()
    make_user_sounds()
    pygame.quit()


if __name__ == '__main__':
    main()
