import hashlib
import json
from typing import Any, Optional

import redis.asyncio as aioredis
import redis.exceptions

from src.app.core.config import settings


class RedisCache:
    """Клиент для работы с Redis."""

    def __init__(self):
        self.client: Optional[aioredis.Redis] = None

    async def connect(self):
        self.client = aioredis.Redis(
            host = settings.REDIS_URL,
            port = 6379,
            decode_responses = True)
        try:
            await self.client.ping()
            return self.client
        except Exception:
            raise redis.exceptions.RedisError("Ошибка подключения к Redis")


    async def disconnect(self):
        if self.client:
            try:
                await self.client.close()
                self.client = None
                return "Redis отключен"
            except Exception:
                raise redis.exceptions.RedisError("Ошибка отключения от Redis")
        else:
            return "Redis уже отключен"

    def _make_key(self, user_id: str, method: str, path: str, query_params: dict) -> str:
        """Формирует ключ кеша."""
        # Сортируем query-параметры для стабильности
        sorted_params = sorted(query_params.items())
        query_str = "&".join(f"{k}={v}" for k, v in sorted_params)
        query_hash = hashlib.sha256(query_str.encode()).hexdigest()[:16]

        return f"cache:{settings.APP_ENV}:{user_id}:{method}:{path}:{query_hash}"

    async def get(self, key: str) -> Optional[dict]:
        try:
            client = await self.connect()
            raw_answer = await client.get(key)
            answer = json.loads(raw_answer)
            return answer

        except Exception:
            return {}


    async def set(self, key: str, value: dict, ttl: int):
        """Сохраняет значение в кеш с TTL."""
        try:
            client = await self.connect()
            await client.set(key, json.dumps(value), ex = ttl)
            return "Значение сохранено"

        except Exception:
            return "Не удалось сохранить значение"



# Глобальный экземпляр
cache = RedisCache()