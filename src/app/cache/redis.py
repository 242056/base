import hashlib
import json
from typing import Optional

import redis.asyncio as aioredis

from src.app.core.config import settings


class RedisCache:
    """Клиент для работы с Redis."""

    def __init__(self):
        self.client: Optional[aioredis.Redis] = None

    async def connect(self):
        """Подключение к Redis (идемпотентно). При отключенном кешe — no-op."""
        if not settings.CACHE_ENABLED:
            return None
        if self.client is not None:
            return self.client
        try:
            self.client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            # Проверим соединение, но без падения приложения при ошибке
            await self.client.ping()
        except Exception:
            # Фоллбек: не используем кеш
            self.client = None
        return self.client

    async def disconnect(self):
        if self.client:
            try:
                await self.client.close()
            finally:
                self.client = None
        return None

    def _make_key(self, user_id: str, method: str, path: str, query_params: dict) -> str:
        """Формирует ключ кеша."""
        # Сортируем query-параметры для стабильности
        sorted_params = sorted(query_params.items())
        query_str = "&".join(f"{k}={v}" for k, v in sorted_params)
        query_hash = hashlib.sha256(query_str.encode()).hexdigest()[:16]

        return f"cache:{settings.APP_ENV}:{user_id}:{method}:{path}:{query_hash}"

    async def get(self, key: str) -> Optional[dict]:
        if not settings.CACHE_ENABLED:
            return None
        try:
            if self.client is None:
                await self.connect()
            if self.client is None:
                return None
            raw_answer = await self.client.get(key)
            if raw_answer is None:
                return None
            return json.loads(raw_answer)
        except Exception:
            return None

    async def set(self, key: str, value: dict, ttl: int):
        """Сохраняет значение в кеш с TTL."""
        if not settings.CACHE_ENABLED:
            return False
        try:
            if self.client is None:
                await self.connect()
            if self.client is None:
                return False
            await self.client.set(key, json.dumps(value, default=str), ex=ttl)
            return True
        except Exception:
            return False


# Глобальный экземпляр
cache = RedisCache()
