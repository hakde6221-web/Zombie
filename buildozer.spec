# Конфигурация сборки Android-версии игры.
# Всё, что здесь написано, используется buildozer/python-for-android.

[app]

# Название под иконкой в лаунчере.
title = Zombie Maze

# Имя пакета и домен. Вместе они дают полное имя приложения:
# com.maze.door. Менять после первой публикации не стоит —
# новое имя = новое приложение (старое останется на телефоне).
package.name = zombiemaze
package.domain = com.maze

# Что копируется в APK. Обязательно должен быть wav — в папке sounds/
# лежат звуки игры.
source.dir = .
source.include_exts = py,png,jpg,jpeg,wav,ogg,mp3,m4a
source.exclude_dirs = .buildozer,bin,.git,.github,tools,__pycache__,dist

# Версия приложения — то, что видно в RuStore. После публикации
# только вверх: 1.2 -> 1.3 ...
version = 1.2

# Версия для Android (versionCode) — целое число, строго растёт при
# каждой сборке. RuStore отклоняет загрузку, если Version Code не
# БОЛЬШЕ, чем у предыдущей опубликованной версии, а Android не даёт
# поставить APK поверх старого.
#
# Схема: YYYYMMDD (например 20261205). Такое число заведомо больше
# того, что python-for-android посчитал бы сам (10 + minSdk + версия;
# для версии 1.0 и minSdk 21 это 102100). Если за день нужно собрать
# несколько раз, счётчик подскажет tools/version.py.
#
# ВАЖНО: номер нельзя уменьшать и нельзя повторять для новой
# публикации — RuStore отклонит файл. Перед сборкой точное значение
# проставляет "python3 tools/version.py bump".
android.numeric_version = 20261205

# Что нужно доставить в сборку:
#   python3  — сам интерпретатор;
#   pygame   — на чём написана игра;
#   pyjnius  — мост к Java (нужен коду ориентации экрана);
#   android  — модуль android (mActivity, app_storage_path).
requirements = python3,pygame,pyjnius,android

# Игра только горизонтальная.
orientation = landscape

# Во весь экран, без панели телефона.
fullscreen = 1

# Иконка: основная + адаптивная (Android 8+).
icon.filename = %(source.dir)s/icon.png
icon.adaptive_foreground.filename = %(source.dir)s/icon_fg.png
icon.adaptive_background.filename = %(source.dir)s/icon_bg.png

# Заставка при запуске.
presplash.filename = %(source.dir)s/presplash.png
android.presplash_color = #000000

# Android API.
android.api = 33
android.minapi = 21

# Только современные телефоны (64 бита). Чтобы собрать ещё и под старые,
# допишите через запятую: armeabi-v7a
android.archs = arm64-v8a

# Релизный артефакт — APK (а не AAB).
android.release_artifact = apk
android.debug_artifact = apk

# Автоматически принимать лицензии Android SDK (нужно для CI).
android.accept_sdk_license = True

# Ключ подписи лежит в секретах GitHub (P4A_RELEASE_*), а не в репозитории.
android.allow_backup = True

# Версия python-for-android зафиксирована: в ней рецепт pygame ещё
# собирается (в новых версиях он сломан).
p4a.bootstrap = sdl2
p4a.branch = v2023.09.16
p4a.commit = e155baf9f94ef6ef0589541210e9cdb20f960d52
