"""Telegram delivery that stays a mock until real credentials exist.

Without TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID nothing leaves the process: the
caller gets status="mocked" plus a preview. The token is never returned, logged,
or stored in an action payload.
"""

import os

import httpx

from ai_service.limits import upstream_timeout


def configured() -> bool:
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))


def preview(text: str, limit: int = 400) -> str:
    return text.strip()[:limit]


async def send_message(text: str, *, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    body = text.strip()
    if not body or len(body) > 4000:
        return {"status": "failed", "detail": "Pesan Telegram harus berisi 1–4000 karakter.",
                "preview": preview(body)}
    chat_ids = [part.strip() for part in os.getenv("TELEGRAM_CHAT_ID", "").split(",") if part.strip()]
    if not configured() or not chat_ids:
        return {
            "status": "mocked",
            "detail": "Kredensial Telegram belum diisi; pesan tidak dikirim.",
            "preview": body,
        }
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    results = []
    for chat_id in chat_ids:
        try:
            async with httpx.AsyncClient(timeout=upstream_timeout(), transport=transport) as client:
                response = await client.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={"chat_id": chat_id, "text": body, "disable_web_page_preview": True},
                )
        except httpx.HTTPError:
            results.append(("failed", "Pengiriman ke Telegram gagal."))
            continue
        if response.status_code == 200:
            results.append(("sent", "Pesan terkirim ke Telegram."))
        else:
            results.append(("failed", f"Telegram HTTP {response.status_code}"))
    if all(status == "sent" for status, _ in results):
        detail = ("Pesan terkirim ke Telegram." if len(results) == 1
                  else f"Pesan terkirim ke {len(results)} chat Telegram.")
        return {"status": "sent", "detail": detail, "preview": body}
    first_failure = next(detail for status, detail in results if status != "sent")
    return {"status": "failed", "detail": first_failure, "preview": body}
