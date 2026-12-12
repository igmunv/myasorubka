from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr
from typing import Optional

class Settings(BaseSettings):

    admin_bot_token: SecretStr
    public_bot_token: SecretStr
    manager_bot_token: SecretStr
    channel_bot_token: SecretStr

    superuser_tg_id: int
    secret_spons_tg_id: int

    channel_tg_id: int
    service_channel_tg_id: int

    postgres_user: SecretStr
    postgres_password: SecretStr
    postgres_host: SecretStr
    postgres_port: int
    postgres_db: SecretStr

    redis_password: SecretStr

    proxy_url: Optional[SecretStr] = None

    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8'
    )

config = Settings()