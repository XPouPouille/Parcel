from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Valeurs initiales lues depuis l'environnement/.env.

    seventeentrack_email, seventeentrack_password, telegram_bot_token et
    telegram_chat_id ne servent que de valeurs par défaut au premier démarrage :
    une fois modifiées depuis la page Réglages de la GUI, ce sont les valeurs
    stockées en base (voir settings_store.py) qui font foi.
    """

    seventeentrack_email: str = ""
    seventeentrack_password: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    poll_interval_minutes: int = 30
    db_path: str = "/app/data/parcel.db"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
