#!/usr/bin/env python3
"""
Telegram IP Notifier cho 3proxy chạy trong Docker.
- Lúc khởi động: gửi 1 tin nhắn Telegram báo IP công + cổng 3128 / 1080
- Sau đó kiểm tra lại mỗi CHECK_INTERVAL giây, IP đổi thì báo tiếp.
- Chỉ dùng thư viện chuẩn Python, không cần cài thêm gì.

Biến môi trường:
  BOT_TOKEN      (bắt buộc) Token bot lấy từ @BotFather
  CHAT_ID        (bắt buộc) ID chat Telegram nhận tin nhắn
  CHECK_INTERVAL (mặc định 300) giây giữa 2 lần kiểm tra IP
  HTTP_PORT      (mặc định 3128)
  SOCKS_PORT     (mặc định 1080)
  PROXY_LOGIN    (mặc định duyoka)
  PROXY_PASSWORD (tùy chọn, chỉ gửi kèm khi SEND_PASSWORD=true)
  SEND_PASSWORD  (mặc định false - không gửi mật khẩu qua Telegram cho an toàn)
"""
import html
import ipaddress
import json
import os
import signal
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("CHAT_ID", "").strip()
CHECK_INTERVAL = int(os.environ.get("CHECK_INTERVAL", "300") or "300")
HTTP_PORT = os.environ.get("HTTP_PORT", "3128").strip()
SOCKS_PORT = os.environ.get("SOCKS_PORT", "1080").strip()
PROXY_LOGIN = os.environ.get("PROXY_LOGIN", "duyoka").strip()
PROXY_PASSWORD = os.environ.get("PROXY_PASSWORD", "").strip()
SEND_PASSWORD = os.environ.get("SEND_PASSWORD", "false").strip().lower() in ("1", "true", "yes", "y")

IPV4_URLS = [
    "https://api.ipify.org",
    "https://ifconfig.me/ip",
    "https://icanhazip.com",
    "https://checkip.amazonaws.com",
]
IPV6_URLS = [
    "https://api64.ipify.org",
]

running = True


def log(msg):
    ts = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def get_ip(urls):
    """Lấy IP công, thử lần lượt nhiều nguồn, trả về None nếu tất cả lỗi."""
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "telegram-ip-notifier/1.0"})
            with urllib.request.urlopen(req, timeout=10) as r:
                text = r.read().decode("utf-8", "ignore").strip()
            # api64.ipify.org có thể trả IPv4 nếu máy không có IPv6, lọc đúng loại
            ip = ipaddress.ip_address(text)
            return str(ip)
        except Exception as e:
            log(f"Không lấy được IP từ {url}: {e}")
    return None


def get_public_ip():
    ipv4 = get_ip(IPV4_URLS)
    ipv6 = None
    # Chỉ thử IPv6 nếu lấy được IPv4, tránh chờ lâu khi máy không có IPv6
    if ipv4:
        try:
            cand = get_ip(IPV6_URLS)
            if cand and ":" in cand:
                ipv6 = cand
        except Exception:
            pass
    return ipv4, ipv6


def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        log("Thiếu BOT_TOKEN hoặc CHAT_ID, không gửi được Telegram.")
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            body = json.loads(r.read().decode("utf-8", "ignore"))
        if body.get("ok"):
            log("Đã gửi Telegram.")
            return True
        log(f"Telegram trả lỗi: {body}")
        return False
    except urllib.error.HTTPError as e:
        try:
            log(f"Telegram HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:300]}")
        except Exception:
            log(f"Telegram HTTP {e.code}")
        return False
    except Exception as e:
        log(f"Lỗi gửi Telegram: {e}")
        return False


def build_message(ipv4, ipv6, title, old_ip=None):
    now = datetime.now(timezone.utc).astimezone().strftime("%H:%M:%S %d/%m/%Y")
    lines = [f"<b>{html.escape(title)}</b>", ""]
    if old_ip:
        lines.append(f"IP cũ: <code>{html.escape(old_ip)}</code>")
        lines.append(f"IP mới: <code>{html.escape(ipv4 or '?')}</code>")
        lines.append("")
    else:
        lines.append(f"🌐 IP công: <code>{html.escape(ipv4 or '?')}</code>")
        if ipv6:
            lines.append(f"🌐 IPv6: <code>{html.escape(ipv6)}</code>")
        lines.append("")
    if ipv4:
        lines.append(f"🔌 HTTP Proxy: <code>{html.escape(ipv4)}:{html.escape(HTTP_PORT)}</code>")
        lines.append(f"🧦 SOCKS5: <code>{html.escape(ipv4)}:{html.escape(SOCKS_PORT)}</code>")
    lines.append(f"👤 User: <code>{html.escape(PROXY_LOGIN)}</code>")
    if SEND_PASSWORD and PROXY_PASSWORD:
        lines.append(f"🔑 Pass: <code>{html.escape(PROXY_PASSWORD)}</code>")
    lines.append(f"🕒 {html.escape(now)}")
    return "\n".join(lines)


def main():
    global running

    def _stop(signum, frame):
        global running
        log("Nhận tín hiệu dừng, thoát...")
        running = False

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    if not BOT_TOKEN or not CHAT_ID:
        log("LỖI: chưa đặt BOT_TOKEN hoặc CHAT_ID.")
        log("Đặt trong file .env rồi chạy lại: docker compose up -d")
        sys.exit(2)
    if CHECK_INTERVAL < 60:
        log("CHECK_INTERVAL nhỏ hơn 60s, ép về 60s để tránh spam.")
        globals()["CHECK_INTERVAL"] = 60

    log(f"Bắt đầu theo dõi IP, kiểm tra mỗi {CHECK_INTERVAL}s. HTTP={HTTP_PORT} SOCKS={SOCKS_PORT}")

    current_ip = None
    current_ipv6 = None
    first = True

    while running:
        ipv4, ipv6 = get_public_ip()
        if ipv4 is None:
            log("Không lấy được IP công, thử lại sau.")
        elif first:
            current_ip, current_ipv6 = ipv4, ipv6
            send_telegram(build_message(ipv4, ipv6, "✅ 3proxy đã khởi động"))
            first = False
        elif ipv4 != current_ip or (ipv6 and ipv6 != current_ipv6):
            old = current_ip
            current_ip, current_ipv6 = ipv4, ipv6
            send_telegram(build_message(ipv4, ipv6, "🔄 IP công đã đổi", old_ip=old))
        else:
            log(f"IP không đổi: {ipv4}")

        # Chờ theo từng giây để dừng ngay khi nhận SIGTERM
        for _ in range(CHECK_INTERVAL):
            if not running:
                break
            time.sleep(1)

    log("Đã dừng.")


if __name__ == "__main__":
    main()
