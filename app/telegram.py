import logging

import aiohttp

from . import settings_store

logger = logging.getLogger("parcel.telegram")


async def send_telegram_message(text: str) -> None:
    creds = settings_store.get_runtime_settings()
    token = creds["telegram_bot_token"]
    chat_id = creds["telegram_chat_id"]
    if not token or not chat_id:
        logger.warning("Telegram non configuré (voir la page Réglages), notification ignorée : %s", text)
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    async with aiohttp.ClientSession() as session:
        async with session.post(url, data=payload) as resp:
            if resp.status != 200:
                body = await resp.text()
                logger.error("Échec de l'envoi Telegram (HTTP %s) : %s", resp.status, body)
