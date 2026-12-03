# Bot Telegram báo IP công cho 3proxy trong Docker

Mỗi lần máy / container khởi động, bot gửi 1 tin nhắn Telegram:

```
✅ 3proxy đã khởi động
🌐 IP công: 103.x.x.x
🔌 HTTP Proxy: 103.x.x.x:3128
🧦 SOCKS5: 103.x.x.x:1080
👤 User: duyoka
🕒 19:40:00 03/12/2026
```

IP đổi thì bot báo tiếp:

```
🔄 IP công đã đổi
IP cũ: 103.x.x.x
IP mới: 103.y.y.y
...
```

Mặc định kiểm tra lại mỗi **5 phút** (`CHECK_INTERVAL=300`), không gửi mật khẩu qua Telegram.

## 1. Lấy BOT_TOKEN

1. Mở Telegram, tìm `@BotFather`, bấm `/newbot`
2. Đặt tên bot, đặt username kết thúc bằng `bot`, ví dụ `vu_proxy_bot`
3. BotFather trả token dạng `123456:ABC-DEF...` — copy token này, **đừng gửi cho ai**.

## 2. Lấy CHAT_ID

1. Tìm đúng bot vừa tạo, bấm `/start` (gửi 1 tin bất kỳ cho bot)
2. Mở trình duyệt, vào địa chỉ sau (thay `<TOKEN>` bằng token ở trên):
   ```
   https://api.telegram.org/bot<TOKEN>/getUpdates
   ```
3. Tìm dòng `"chat":{"id":123456789` — số đó là `CHAT_ID`.
   - Cách nhanh khác: nhắn cho `@userinfobot`, nó trả luôn ID của bạn.
   - Nếu muốn bot nhắn vào nhóm: thêm bot vào nhóm, gửi 1 tin trong nhóm, rồi mở `getUpdates` sẽ thấy `id` của nhóm (số âm, ví dụ `-100123...`).

## 3. Chạy (cả 3proxy + bot cùng lúc)

Trên máy đã cài Docker (VPS / PC Linux):

```bash
# Giải nén gói này ra, vào thư mục
cd 3proxy-telegram-ip

# Tạo file .env từ mẫu, rồi sửa BOT_TOKEN, CHAT_ID, PROXY_PASSWORD
cp .env.example .env
nano .env

# Chạy, tự chạy lại theo máy khởi động
sudo docker compose up -d --build

# Xem log
sudo docker compose logs -f ip-notifier
sudo docker ps
```

Lần đầu chạy xong, Telegram sẽ nhận được tin `✅ 3proxy đã khởi động` ngay.

Muốn dừng: `sudo docker compose down`
Muốn chạy lại sau khi sửa `.env`: `sudo docker compose up -d --build`

## 4. Chỉ chạy riêng bot (khi 3proxy đã chạy bằng `docker run` rồi)

Không cần `docker-compose`, chỉ cần build rồi chạy container bot:

```bash
cd 3proxy-telegram-ip
sudo docker build -t telegram-ip-notifier ./notifier

sudo docker run -d --name telegram-ip-notifier --restart unless-stopped \
  -e BOT_TOKEN='123456:ABC-DEF...' \
  -e CHAT_ID='123456789' \
  -e CHECK_INTERVAL=300 \
  -e HTTP_PORT=3128 \
  -e SOCKS_PORT=1080 \
  -e PROXY_LOGIN=duyoka \
  telegram-ip-notifier

sudo docker logs -f telegram-ip-notifier
```

Muốn kèm mật khẩu trong tin nhắn thì thêm 2 biến:
`-e SEND_PASSWORD=true -e PROXY_PASSWORD='mat-khau-cua-ban'`

## 5. Kiểm tra nhanh

```bash
# Bot có đang chạy không
sudo docker ps | grep telegram-ip-notifier

# Xem nó lấy được IP chưa, gửi Telegram chưa
sudo docker logs telegram-ip-notifier

# Test tay: gửi 1 tin thử bằng curl (thay TOKEN và CHAT_ID)
curl -s "https://api.telegram.org/bot<TOKEN>/sendMessage" \
  -d "chat_id=<CHAT_ID>" -d "text=Test bot OK"
```

## 6. Ghi chú

- `restart: unless-stopped` ở cả 2 service nên máy khởi động lại là proxy + bot tự chạy lại, không cần chạy tay.
- Lỗi hay gặp:
  - `Chua dat BOT_TOKEN trong file .env` → chưa tạo `.env` hoặc chưa điền token. Chạy `cp .env.example .env` rồi sửa.
  - Không nhận được tin nhắn → kiểm tra đã `/start` với bot chưa, `CHAT_ID` đúng chưa, xem log `docker logs telegram-ip-notifier`.
  - `permission denied ... docker.sock` → thêm `sudo` ở đầu lệnh docker, hoặc `sudo usermod -aG docker $USER` rồi đăng nhập lại.
- File `.env` chứa token + mật khẩu, đừng up lên GitHub / đừng gửi cho người khác.
