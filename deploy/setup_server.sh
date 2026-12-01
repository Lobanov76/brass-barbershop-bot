#!/usr/bin/env bash
# Разворачивает бота на чистом Debian/Ubuntu-сервере и запускает как службу (systemd).
# Запуск на сервере:  bash setup_server.sh https://github.com/<user>/brass-barbershop-bot.git
# Перед этим положите файл .env в /opt/brass-bot/.env (или рядом со скриптом).
set -euo pipefail

REPO_URL="${1:?Укажите ссылку на репозиторий}"
APP_DIR=/opt/brass-bot
SERVICE=brass-bot

sudo apt-get update -qq
sudo apt-get install -y -qq python3 python3-venv git

# swap 1 ГБ — у бесплатного e2-micro всего 1 ГБ памяти, так установка зависимостей не упадёт
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 1G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

sudo useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin brassbot 2>/dev/null || true
if [ -d "$APP_DIR/.git" ]; then
  sudo git -C "$APP_DIR" pull --ff-only
else
  ENV_BACKUP=""
  [ -f "$APP_DIR/.env" ] && ENV_BACKUP=$(mktemp) && sudo cp "$APP_DIR/.env" "$ENV_BACKUP"
  sudo rm -rf "$APP_DIR"
  sudo git clone --depth 1 "$REPO_URL" "$APP_DIR"
  [ -n "$ENV_BACKUP" ] && sudo mv "$ENV_BACKUP" "$APP_DIR/.env"
fi
[ -f "$APP_DIR/.env" ] || { [ -f "$(dirname "$0")/.env" ] && sudo cp "$(dirname "$0")/.env" "$APP_DIR/.env"; }
[ -f "$APP_DIR/.env" ] || { echo "Нет $APP_DIR/.env — скопируйте его на сервер и запустите скрипт снова"; exit 1; }

sudo python3 -m venv "$APP_DIR/.venv"
sudo "$APP_DIR/.venv/bin/pip" install -q --disable-pip-version-check -r "$APP_DIR/requirements.txt"
sudo chown -R brassbot:brassbot "$APP_DIR"
sudo chmod 600 "$APP_DIR/.env"

sudo tee /etc/systemd/system/$SERVICE.service >/dev/null <<EOF
[Unit]
Description=Brass Barbershop Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
User=brassbot
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/.venv/bin/python bot.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now $SERVICE
sleep 5
sudo systemctl --no-pager status $SERVICE | head -n 5
sudo journalctl -u $SERVICE -n 5 --no-pager
