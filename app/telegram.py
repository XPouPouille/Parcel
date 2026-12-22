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


async def send_test_message(tracking_number: str = "TEST123456FR") -> tuple[bool, str]:
    """Envoie un faux colis de test sur Telegram pour vérifier la configuration."""
    creds = settings_store.get_runtime_settings()
    token = creds["telegram_bot_token"]
    chat_id = creds["telegram_chat_id"]
    if not token or not chat_id:
        return False, "token et/ou chat ID manquant (voir ci-dessus)."

    text = (
        "\U0001F4E6 <b>Colis de test (faux colis)</b>\n"
        "Statut : Pris en charge \u2192 <b>En transit</b>\n"
        "Ceci est un message de test envoyé depuis Parcel.\n"
        f"Suivi : {tracking_number}"
    )
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=payload) as resp:
                body = await resp.text()
                if resp.status == 200:
                    return True, "message envoyé, vérifiez votre Telegram."
                return False, f"HTTP {resp.status} — {body}"
    except Exception as exc:
        return False, f"erreur de connexion ({exc})."
