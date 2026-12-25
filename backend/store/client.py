"""Connexion Redis unique (redis-py)"""
import redis
from config import Config

_client = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(Config.REDIS_URL, decode_responses=True)
    return _client


def reset_client():
    global _client
    _client = None


def ping() -> bool:
    try:
        return bool(get_redis().ping())
    except redis.RedisError:
        return False
