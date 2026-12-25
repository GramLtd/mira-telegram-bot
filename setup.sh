#!/bin/bash
set -eu
cd "$(dirname "$0")"
umask 077
if [ "$(id -u)" = 0 ]; then admin=(); else admin=(sudo); fi
"${admin[@]}" apt-get update
"${admin[@]}" apt-get install -y --no-install-recommends python3-venv ffmpeg espeak-ng
python3 -m venv .venv
.venv/bin/pip install --no-cache-dir -r requirements.txt
if [ ! -f .env ]; then
 read -rsp 'Токен @BotFather: ' token; echo
 read -rsp 'Ключ Groq Free: ' key; echo
 read -rp 'Ваш числовой Telegram ID: ' owner
 [[ "$owner" =~ ^[0-9]+$ && -n "$token" && -n "$key" ]] || exit 1
 printf 'TELEGRAM_BOT_TOKEN=%s\nGROQ_API_KEY=%s\nOWNER_ID=%s\n' "$token" "$key" "$owner" > .env
fi
nohup .venv/bin/python -u bot.py </dev/null >bot.log 2>&1 &
echo $! > bot.pid
echo 'Проверьте /start в Telegram. Для диагностики откройте bot.log.'
