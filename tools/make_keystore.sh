#!/bin/bash
# Создаёт ключ подписи для APK и печатает его в виде строки для
# секрета GitHub (KEYSTORE_BASE64).
#
# Запуск:  bash tools/make_keystore.sh
# Результат: maze.keystore рядом с этим скриптом и строка base64,
# которую нужно один раз вставить в настройках репозитория.

set -e
cd "$(dirname "$0")/.."

STORE=maze.keystore
PASS=maze123456
ALIAS=maze

if [ -f "$STORE" ]; then
  echo "Файл $STORE уже есть. Чтобы создать новый, удалите его:"
  echo "    rm $STORE"
  exit 1
fi

keytool -genkeypair -v \
  -keystore "$STORE" \
  -alias "$ALIAS" \
  -keyalg RSA -keysize 2048 -validity 10950 \
  -storepass "$PASS" -keypass "$PASS" \
  -dname "CN=Door, OU=Game, O=Maze, L=City, S=State, C=RU"

echo
echo "Готово: $STORE"
echo
echo "Скопируйте строку ниже и вставьте её в GitHub:"
echo "  Settings -> Secrets and variables -> Actions -> New repository secret"
echo "  Name:  KEYSTORE_BASE64"
echo "  Value: (одна длинная строка)"
echo
base64 -w 0 "$STORE"
echo
