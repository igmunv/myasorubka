from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from pydantic import SecretStr

from shared.config import config


def create_bot(
    token: str | SecretStr,
    *,
    proxy_url: str | SecretStr | None = None,
    parse_mode: str | None = "HTML",
) -> Bot:
    raw_token = token.get_secret_value() if isinstance(token, SecretStr) else token

    if proxy_url is not None:
        raw_proxy: str | None = (
            proxy_url.get_secret_value() if isinstance(proxy_url, SecretStr) else proxy_url
        )
    else:
        raw_proxy = config.proxy_url.get_secret_value() if config.proxy_url else None

    session = AiohttpSession(proxy=raw_proxy) if raw_proxy else None
    default = DefaultBotProperties(parse_mode=parse_mode) if parse_mode else None

    return Bot(token=raw_token, session=session, default=default)