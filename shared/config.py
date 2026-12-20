from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr
from typing import Optional

class Settings(BaseSettings):

    admin_bot_token: SecretStr
    public_bot_token: SecretStr
    manager_bot_token: SecretStr
    channel_bot_token: SecretStr

    admin_user_tg_id: int

    channel_tg_id: int
    service_channel_tg_id: int

    mentorship_photo_ids: list[str]

    postgres_user: SecretStr
    postgres_password: SecretStr
    postgres_host: SecretStr
    postgres_port: int
    postgres_db: SecretStr

    redis_user: SecretStr
    redis_password: SecretStr
    redis_host: SecretStr
    redis_port: SecretStr
    redis_db: SecretStr
    
    proxy_url: Optional[SecretStr] = None

    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8'
    )

config = Settings()