import redis.asyncio as aioredis

from shared.config import config


def get_redis_url():
    return (
            f"redis://{config.redis_user.get_secret_value()}:"
            f"{config.redis_password.get_secret_value()}@"
            f"{config.redis_host.get_secret_value()}:{config.redis_port.get_secret_value()}/"
            f"{config.redis_db.get_secret_value()}"
            )


def get_redis_client():
    return aioredis.from_url(
        get_redis_url(),
        socket_timeout=15,
        socket_connect_timeout=5,
    )