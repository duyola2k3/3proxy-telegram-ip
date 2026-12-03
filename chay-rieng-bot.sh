#!/bin/bash
# Chạy RIÊNG bot báo IP, dùng khi 3proxy đã chạy bằng docker run rồi.
# Cách dùng: sửa BOT_TOKEN và CHAT_ID bên dưới rồi chạy:
#   sudo bash chay-rieng-bot.sh
set -e
cd "$(dirname "$0")"

BOT_TOKEN="dat-token-bot-cua-ban-vao-day"
CHAT_ID="123456789"

sudo docker build -t telegram-ip-notifier ./notifier
sudo docker rm -f telegram-ip-notifier 2>/dev/null || true
sudo docker run -d --name telegram-ip-notifier --restart unless-stopped \
  -e BOT_TOKEN="$BOT_TOKEN" \
  -e CHAT_ID="$CHAT_ID" \
  -e CHECK_INTERVAL=300 \
  -e HTTP_PORT=3128 \
  -e SOCKS_PORT=1080 \
  -e PROXY_LOGIN=duyoka \
  telegram-ip-notifier

echo "Da chay bot. Xem log:"
sudo docker logs -f telegram-ip-notifier
