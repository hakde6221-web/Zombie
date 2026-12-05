#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Починка Android SDK для сборки Zombie Maze.

Зачем этот файл
---------------
5 декабря 2026 года сборка в GitHub Actions упала на пустом месте:

    # Run (expect) [... 'sdkmanager', 'build-tools;38.0.0rc1']
    Warning: Failed to find package build-tools;38.0.0rc1
    # build-tools folder not found .../android-sdk/build-tools
    # Aidl not found, please install it.

Причина — в том, как buildozer выбирает версию build-tools
(buildozer/targets/android.py):

    build_tools_versions.append(parse(version))          # "38.0.0-rc1"
    latest_v_build_tools = sorted(available_v_build_tools)[-1]
    self._android_update_sdk(f"build-tools;{latest_v_build_tools}")

packaging.version.parse("38.0.0-rc1") даёт Version('38.0.0rc1'), и его
str() — это строка "38.0.0rc1" БЕЗ дефиса. В репозитории Google этот пакет
называется "build-tools;38.0.0-rc1" (с дефисом). buildozer просит
несуществующий пакет, sdkmanager его не ставит, каталог build-tools не
появляется — и сборка падает на проверке aidl.

Починка (две независимые вещи, обе идемпотентны):

1. Ставим СТАБИЛЬНЫЙ build-tools заранее. Из списка sdkmanager берём все
   пакеты build-tools, выбрасываем пре-релизы (rc/beta) и ставим самый
   свежий стабильный (сейчас это 37.0.0). Дальше buildozer найдёт aidl и
   спокойно продолжит сборку, даже если не сможет поставить свой
   (ненужный) пре-релиз.

2. Правим выбор версии в самом buildozer, чтобы он больше не пытался
   ставить пре-релизные сборки. Если buildozer обновится и этот код
   изменится, правка просто не применится — тогда всё равно спасёт
   пункт 1.

Запуск вручную:

    python3 tools/sdk_fix.py
"""

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import zipfile

# Тот самый архив command-line tools, который качает сам buildozer
# (buildozer/targets/android.py, DEFAULT_SDK_TAG = 6514223).
CMDLINE_TOOLS_URL = (
    "https://dl.google.com/android/repository/commandlinetools-linux-6514223_latest.zip"
)

# Стабильная версия build-tools: только цифры и точки. Любой rc/beta/
# preview отсеивается, потому что пакет с таким именем не ставится.
STABLE_RE = re.compile(r"^\d+(\.\d+)*$")

BUILD_TOOLS_RE = re.compile(r"^\s*build-tools;(\S+)")

DEFAULT_SDK_DIR = os.path.join(
    os.path.expanduser("~"), ".buildozer", "android", "platform", "android-sdk"
)


def log(message):
    sys.stdout.write("[sdk_fix] %s\n" % message)
    sys.stdout.flush()


def _spec_value(spec, key, default=None):
    """Значение настройки из buildozer.spec (без inline-комментария)."""
    try:
        with open(spec, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.split("#", 1)[0].strip()
                if not line or line.startswith("["):
                    continue
                name, sep, value = line.partition("=")
                if sep and name.strip() == key:
                    value = value.strip()
                    if value:
                        return value
    except OSError:
        pass
    return default


def sdk_dir(spec="buildozer.spec"):
    """Каталог Android SDK, который использует buildozer."""
    configured = _spec_value(spec, "android.sdk_path")
    if configured:
        return os.path.expanduser(configured)
    return DEFAULT_SDK_DIR


def sdkmanager_path(sdk):
    return os.path.join(sdk, "tools", "bin", "sdkmanager")


def _run(cmd, **kwargs):
    return subprocess.run(
        cmd,
        stdout=kwargs.pop("stdout", subprocess.PIPE),
        stderr=kwargs.pop("stderr", subprocess.STDOUT),
        text=True,
        **kwargs
    )


def ensure_sdkmanager(sdk):
    """Готовит каталог SDK ровно так, как это делает buildozer."""
    manager = sdkmanager_path(sdk)
    if os.path.isfile(manager):
        return manager

    os.makedirs(sdk, exist_ok=True)
    archive = os.path.join(sdk, "cmdline-tools.zip")
    log("качаю Android SDK command-line tools")
    _run(["curl", "-fsSL", "-o", archive, CMDLINE_TOOLS_URL], check=True)

    if shutil.which("unzip"):
        _run(["unzip", "-q", "-o", archive, "-d", sdk], check=True)
    else:
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(sdk)
        # zipfile не сохраняет права — возвращаем исполняемость
        for root, _dirs, files in os.walk(sdk):
            for name in files:
                path = os.path.join(root, name)
                try:
                    os.chmod(path, os.stat(path).st_mode | 0o111)
                except OSError:
                    pass
    os.remove(archive)

    if not os.path.isfile(manager):
        raise SystemExit("[sdk_fix] НЕ НАЙДЕН sdkmanager: %s" % manager)
    return manager


def accept_licenses(manager, sdk):
    """Соглашаемся с лицензиями Android SDK (иначе установка встанет)."""
    try:
        subprocess.run(
            "yes | '%s' --sdk_root='%s' --licenses" % (manager, sdk),
            shell=True,
            timeout=600,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


def newest_stable_build_tools(manager, sdk):
    """Самый свежий СТАБИЛЬНЫЙ build-tools из репозитория Google."""
    result = _run([manager, "--sdk_root=%s" % sdk, "--list"], timeout=900)
    versions = []
    for line in (result.stdout or "").splitlines():
        match = BUILD_TOOLS_RE.match(line)
        if not match:
            continue
        raw = match.group(1)
        if STABLE_RE.match(raw):
            versions.append(raw)
    if not versions:
        return None
    return max(versions, key=lambda v: tuple(int(p) for p in v.split(".")))


def _buildozer_dir():
    """Каталог установленного пакета buildozer (без его импорта)."""
    try:
        spec = importlib.util.find_spec("buildozer")
    except Exception:
        spec = None
    locations = list(getattr(spec, "submodule_search_locations", []) or [])
    if locations:
        return locations[0]
    try:
        import buildozer
    except ImportError:
        return None
    module_file = getattr(buildozer, "__file__", None)
    if module_file:
        return os.path.dirname(os.path.abspath(module_file))
    return None


def patch_buildozer():
    """Убирает из buildozer выбор пре-релизных build-tools.

    Возвращает True, если правка применена (или уже была применена).
    """
    base = _buildozer_dir()
    if not base:
        return False

    path = os.path.join(base, "targets", "android.py")
    try:
        with open(path, encoding="utf-8") as fh:
            source = fh.read()
    except OSError:
        return False

    if "is_prerelease" in source:
        return True

    old = "            build_tools_versions.append(parse(version))"
    new = (
        "            _v = parse(version)\n"
        "            if getattr(_v, 'is_prerelease', False):\n"
        "                continue  # пре-релизные build-tools ставить нельзя\n"
        "            build_tools_versions.append(_v)"
    )
    if old not in source:
        return False

    with open(path, "w", encoding="utf-8") as fh:
        fh.write(source.replace(old, new, 1))
    return True


def ensure(spec="buildozer.spec"):
    """Готовит Android SDK так, чтобы сборка точно дошла до APK."""
    sdk = sdk_dir(spec)

    if patch_buildozer():
        log("buildozer: пре-релизные build-tools больше не выбираются")
    else:
        log("buildozer: правка не применилась, ставим стабильный build-tools заранее")

    manager = ensure_sdkmanager(sdk)
    accept_licenses(manager, sdk)

    version = newest_stable_build_tools(manager, sdk)
    if not version:
        raise SystemExit("[sdk_fix] не нашлось ни одного стабильного build-tools")
    log("стабильный build-tools: %s" % version)

    api = _spec_value(spec, "android.api", "33")
    packages = [
        "build-tools;%s" % version,
        "platform-tools",
        "platforms;android-%s" % api,
    ]
    _run(
        [manager, "--sdk_root=%s" % sdk] + packages,
        input="y\n" * 50,
        timeout=1800,
        check=True,
    )

    aidl = os.path.join(sdk, "build-tools", version, "aidl")
    if not os.path.isfile(aidl):
        raise SystemExit("[sdk_fix] aidl не появился: %s" % aidl)
    log("aidl на месте: %s" % aidl)
    return version


if __name__ == "__main__":
    ensure(sys.argv[1] if len(sys.argv) > 1 else "buildozer.spec")
