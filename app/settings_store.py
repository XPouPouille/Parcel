"""Réglages modifiables à chaud depuis la GUI (identifiants 17track, bot Telegram).

Les valeurs lues depuis .env (app.config.settings) ne servent que de défauts au
premier démarrage. Une fois enregistrées via la page Réglages, les valeurs
stockées dans la table SQLite `settings` prennent le dessus.
"""

from . import db
from .config import settings as env_settings

_DEFAULTS = {
    "seventeentrack_email": env_settings.seventeentrack_email,
    "seventeentrack_password": env_settings.seventeentrack_password,
    "telegram_bot_token": env_settings.telegram_bot_token,
    "telegram_chat_id": env_settings.telegram_chat_id,
    "poll_interval_minutes": str(env_settings.poll_interval_minutes),
}


def get_runtime_settings() -> dict[str, str]:
    stored = db.get_settings()
    return {key: stored.get(key, default) for key, default in _DEFAULTS.items()}


def update_runtime_settings(**values: str) -> None:
    changes = {key: value for key, value in values.items() if key in _DEFAULTS and value}
    db.set_settings(changes)
