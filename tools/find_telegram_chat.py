"""Find the chat ID for a Telegram bot without ever printing the token.

1. Create a bot with @BotFather and put its token in `.env` (TELEGRAM_BOT_TOKEN).
2. Add the bot to the target group, or send it a direct message.
3. Run:  python tools/find_telegram_chat.py
4. Copy the printed id into `.env` as TELEGRAM_CHAT_ID, then restart the service.
"""

import json
import os
import urllib.error
import urllib.request

from dotenv import load_dotenv


def main() -> None:
    load_dotenv(".env")
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("TELEGRAM_BOT_TOKEN masih kosong di .env. Buat bot lewat @BotFather dulu.")
        return
    url = f"https://api.telegram.org/bot{token}/getUpdates"
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        print(f"Telegram menolak permintaan (HTTP {error.code}). Periksa token.")
        return
    except urllib.error.URLError as error:
        print(f"Tidak bisa menghubungi Telegram: {error.reason}")
        return
    if not payload.get("ok"):
        print("Respons Telegram tidak ok:", payload.get("description", "tanpa keterangan"))
        return
    updates = payload.get("result", [])
    if not updates:
        print("Belum ada pembaruan. Kirim satu pesan ke bot atau grup, lalu jalankan lagi.")
        return
    seen = {}
    for update in updates:
        for key in ("message", "edited_message", "channel_post", "my_chat_member", "chat_member"):
            event = update.get(key) or {}
            chat = event.get("chat") or {}
            if chat.get("id"):
                seen[chat["id"]] = {
                    "type": chat.get("type"),
                    "title": chat.get("title") or chat.get("username") or chat.get("first_name"),
                }
    if not seen:
        print("Pembaruan ada, tetapi tidak memuat chat. Tambahkan bot ke grup atau kirim DM dulu.")
        return
    print("Chat yang ditemukan (salin id ke TELEGRAM_CHAT_ID):")
    for chat_id, detail in seen.items():
        print(f"  id={chat_id}  jenis={detail['type']}  nama={detail['title']}")


if __name__ == "__main__":
    main()
