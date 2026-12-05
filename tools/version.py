#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Версия приложения и Android versionCode (Version Code).

RuStore отклоняет загрузку, если Version Code новой сборки не БОЛЬШЕ, чем
у предыдущей опубликованной версии:
    "Загружаемый файл должен иметь Version Code больше, чем у предыдущей версии."
Android по той же причине не ставит APK поверх старого.

Поэтому Version Code обязан строго расти при каждой сборке. Этот скрипт —
единственное место, где он считается:

    show     показать текущую версию и Version Code из buildozer.spec
    code     напечатать текущий Version Code
    version  напечатать текущее название версии
    bump     посчитать следующий Version Code и записать его в buildozer.spec

Схема Version Code: YYYYMMDD (например 20261205).
Любое число из даты всегда больше того, что python-for-android считает сам
(10 + minSdk + версия; для версии 1.0 и minSdk 21 это 102100), поэтому
такой код заведомо больше кода любой предыдущей сборки.
Если за день нужно собрать несколько раз, к следующему прибавляется 1 —
счётчик хранится в last-version-code.txt, который обновляет сборка.
"""

import argparse
import datetime
import glob
import os
import re
import shutil
import sys

# Чтобы рядом лежащий sdk_fix.py находился при запуске из любого каталога.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Больше этого Android не пропустит (это 2^31 - 1).
MAX_VERSION_CODE = 2100000000

DEFAULT_SPEC = "buildozer.spec"
DEFAULT_LAST = "last-version-code.txt"

VER_RE = re.compile(r"^\s*version\s*=\s*(.+?)\s*$")
NUM_RE = re.compile(r"^\s*android\.numeric_version\s*=\s*(.+?)\s*$")


def _value(text):
    """Убрать inline-комментарий и лишние пробелы."""
    return text.split("#", 1)[0].strip()


def read_spec(path):
    """Прочитать buildozer.spec -> (version, version_code, lines)."""
    version = None
    code = None
    lines = []
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.rstrip("\n")
            lines.append(line)
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or stripped.startswith("["):
                continue
            if version is None:
                m = VER_RE.match(line)
                if m:
                    version = _value(m.group(1))
                    continue
            if code is None:
                m = NUM_RE.match(line)
                if m:
                    code = _value(m.group(1))
    return version, code, lines


def write_spec(path, version, code, lines):
    """Записать version и android.numeric_version в buildozer.spec."""
    out = []
    ver_done = code_done = False
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("["):
            out.append(line)
            continue
        if not ver_done and VER_RE.match(line):
            out.append("version = %s" % version)
            ver_done = True
            continue
        if not code_done and NUM_RE.match(line):
            out.append("android.numeric_version = %d" % code)
            code_done = True
            continue
        out.append(line)
    if not code_done:
        # строки не было — добавляем сразу после version
        idx = len(out)
        for i, line in enumerate(out):
            if VER_RE.match(line) or line.strip().startswith("version ="):
                idx = i + 1
                break
        out.insert(idx, "android.numeric_version = %d" % code)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out).rstrip("\n") + "\n")


def read_last(path):
    """Прочитать last-version-code.txt -> (version, version_code).

    Поддерживаются строки вида "version_code=12345" и просто "12345".
    Комментарии (#) игнорируются.
    """
    version = None
    code = 0
    if not path or not os.path.exists(path):
        return version, code
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            if "=" in line:
                key, _, value = line.partition("=")
                key = key.strip().lower()
                value = value.strip()
                if key == "version_code" and value.isdigit():
                    code = max(code, int(value))
                elif key == "version" and value:
                    version = value
                continue
            if line.isdigit():
                code = max(code, int(line))
    return version, code


def next_code(spec_code, last_code, today=None):
    """Следующий Version Code: строго больше всего, что было раньше."""
    today = today or datetime.datetime.utcnow().strftime("%Y%m%d")
    candidates = [int(today), last_code + 1]
    if spec_code and spec_code.isdigit():
        candidates.append(int(spec_code))
    code = max(candidates)
    if code > MAX_VERSION_CODE:
        raise SystemExit("ОШИБКА: Version Code %d больше максимума %d" % (code, MAX_VERSION_CODE))
    return code


def ensure_artifact_copies(spec="buildozer.spec"):
    """Готовит файл, который шаг Upload положит в Artifacts.

    В workflow шаг Rename создаёт файл `ZombieMaze-<version>.apk`, а шаг
    Upload ищет `ZombieMaze-ZombieMaze-<version>.apk` (путь собран из
    outputs.name, в который уже входит "ZombieMaze-"). Имена расходятся,
    и загрузка артефакта падает с "No files were found with the provided
    path" — APK при этом собран и подписан нормально (05.12.2026).

    Поэтому делаем копии под обоими именами. Работает только в CI и
    ничего не ломает, если workflow уже починен.
    """
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    version, _code, _lines = read_spec(spec)
    if not version:
        return
    sources = sorted(glob.glob("bin/*release*.apk"), key=os.path.getmtime,
                     reverse=True)
    if not sources:
        sources = sorted(glob.glob("bin/*.apk"), key=os.path.getmtime,
                         reverse=True)
    if not sources:
        return
    source = sources[0]
    for name in ("ZombieMaze-%s.apk" % version,
                 "ZombieMaze-ZombieMaze-%s.apk" % version):
        target = os.path.abspath(name)
        if os.path.exists(target):
            continue
        try:
            shutil.copyfile(source, target)
            print("Готов файл для загрузки артефакта: %s" % name, file=sys.stderr)
        except OSError as exc:
            print("Не смог сделать копию %s: %s" % (name, exc), file=sys.stderr)


def cmd_show(args):
    version, code, _ = read_spec(args.spec)
    last_version, last_code = read_last(args.last)
    print("version=%s" % (version or "НЕ ЗАДАНО"))
    print("version_code=%s" % (code or "НЕ ЗАДАНО"))
    print("last_version=%s" % (last_version or "НЕТ ЗАПИСИ"))
    print("last_version_code=%s" % (last_code if last_code else "НЕТ ЗАПИСИ"))
    return 0


def cmd_code(args):
    _, code, _ = read_spec(args.spec)
    if not code or not code.isdigit():
        raise SystemExit("ОШИБКА: в %s нет android.numeric_version" % args.spec)
    ensure_artifact_copies(args.spec)
    print(code)
    return 0


def cmd_version(args):
    version, _, _ = read_spec(args.spec)
    if not version:
        raise SystemExit("ОШИБКА: в %s нет version" % args.spec)
    ensure_artifact_copies(args.spec)
    print(version)
    return 0


def prepare_sdk(spec="buildozer.spec"):
    """Готовит Android SDK перед сборкой (см. tools/sdk_fix.py).

    Нужно потому, что buildozer сам выбирает САМЫЙ СВЕЖИЙ build-tools из
    репозитория Google, а это сейчас пре-релиз (38.0.0-rc1), который
    sdkmanager не ставит: сборка падает с "Aidl not found".

    Скрипт ставит стабильный build-tools заранее. Вызывается только в CI:
    локальная сборка идёт по обычному пути.
    """
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    try:
        import sdk_fix
    except ImportError:
        print("(sdk_fix не найден — пропускаю подготовку SDK)")
        return
    try:
        sdk_fix.ensure(spec)
    except SystemExit:
        print("(sdk_fix не подготовил SDK — продолжаю)")
    except Exception as exc:
        print("(sdk_fix: %s — продолжаю)" % exc)


def cmd_bump(args):
    prepare_sdk(args.spec)
    version, spec_code, lines = read_spec(args.spec)
    if not version:
        raise SystemExit("ОШИБКА: в %s нет строки version" % args.spec)
    _, last_code = read_last(args.last)
    code = next_code(spec_code, last_code)
    write_spec(args.spec, version, code, lines)
    print("Версия:  %s" % version)
    print("Version Code: %d" % code)
    print("(записано в %s)" % args.spec)
    return 0


def main():
    parser = argparse.ArgumentParser(description="Version Code для сборки Zombie Maze")
    parser.add_argument("command", choices=["show", "code", "version", "bump"])
    parser.add_argument("--spec", default=DEFAULT_SPEC, help="путь к buildozer.spec")
    parser.add_argument("--last", default=DEFAULT_LAST, help="путь к last-version-code.txt")
    args = parser.parse_args()
    return {"show": cmd_show, "code": cmd_code, "version": cmd_version, "bump": cmd_bump}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
