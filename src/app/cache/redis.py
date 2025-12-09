import json
import logging
from typing import Optional

import redis.asyncio as aioredis

from src.app.core.config import settings
from src.app.cache.keys import make_cache_index_key

logger = logging.getLogger("cache")


class RedisCache:
    """Клиент для работы с Redis через DI."""

    def __init__(self, client: aioredis.Redis):
        """
        Инициализация с внешним Redis-клиентом (DI).
        
        Args:
            client: Асинхронный Redis-клиент из пула соединений
        """
        self.client = client

    async def get(self, key: str) -> Optional[dict]:
        if not settings.CACHE_ENABLED:
            return None
        try:
            raw_answer = await self.client.get(key)
            if raw_answer is None:
                return None
            return json.loads(raw_answer)
        except Exception:
            return None

    async def set(self, key: str, value: dict, ttl: int, user_id: str, resource: str = "tasks") -> bool:
        """
        Сохраняет значение в кеш с TTL и добавляет ключ в индексное множество.
        """
        if not settings.CACHE_ENABLED:
            return False
        try:
            json_value = json.dumps(value, default=str)

            # Проверка размера (Cache Bloat prevention)
            if len(json_value.encode("utf-8")) > settings.CACHE_MAX_BYTES:
                logger.warning(f"Cache value too large for key {key}, skipping")
                return False

            # Используем pipeline для атомарности добавления в кеш и индекс
            async with self.client.pipeline(transaction=True) as pipe:
                await pipe.set(key, json_value, ex=ttl)

                # Добавляем ключ в индексное множество
                index_key = make_cache_index_key(user_id, resource)
                await pipe.sadd(index_key, key)
                await pipe.expire(index_key, ttl)  # Продлеваем жизнь индекса

                await pipe.execute()

            return True
        except Exception as e:
            logger.error(f"Error setting cache for key {key}: {e}")
            return False

    async def invalidate_user_cache(self, user_id: str, resource: str = "tasks") -> None:
        """
        Инвалидирует весь кеш пользователя для заданного ресурса.
        Использует индексное множество для поиска ключей.
        """
        if not settings.CACHE_ENABLED:
            return

        try:
            index_key = make_cache_index_key(user_id, resource)

            # Получаем все ключи из индекса
            keys_to_delete = await self.client.smembers(index_key)

            if not keys_to_delete:
                return

            # Атомарно удаляем ключи и сам индекс
            async with self.client.pipeline(transaction=True) as pipe:
                await pipe.delete(*keys_to_delete)
                await pipe.delete(index_key)
                await pipe.execute()

            logger.info(f"Invalidated {len(keys_to_delete)} keys for user {user_id} resource {resource}")

        except Exception as e:
            logger.error(f"Error invalidating cache for user {user_id}: {e}")


# ===== Legacy-совместимый глобальный объект (будет удален в финальном рефакторинге) =====
class LegacyRedisCache:
    """Устаревший клиент для обратной совместимости. Будет удален."""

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
            await self.client.ping()
        except Exception:
            self.client = None
        return self.client

    async def disconnect(self):
        if self.client:
            try:
                await self.client.close()
            finally:
                self.client = None
        return None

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

    async def set(self, key: str, value: dict, ttl: int, user_id: str, resource: str = "tasks") -> bool:
        if not settings.CACHE_ENABLED:
            return False
        try:
            if self.client is None:
                await self.connect()
            if self.client is None:
                return False

            json_value = json.dumps(value, default=str)

            if len(json_value.encode("utf-8")) > settings.CACHE_MAX_BYTES:
                logger.warning(f"Cache value too large for key {key}, skipping")
                return False

            async with self.client.pipeline(transaction=True) as pipe:
                await pipe.set(key, json_value, ex=ttl)
                index_key = make_cache_index_key(user_id, resource)
                await pipe.sadd(index_key, key)
                await pipe.expire(index_key, ttl)
                await pipe.execute()

            return True
        except Exception as e:
            logger.error(f"Error setting cache for key {key}: {e}")
            return False

    async def invalidate_user_cache(self, user_id: str, resource: str = "tasks") -> None:
        if not settings.CACHE_ENABLED:
            return

        try:
            if self.client is None:
                await self.connect()
            if self.client is None:
                return

            index_key = make_cache_index_key(user_id, resource)
            keys_to_delete = await self.client.smembers(index_key)

            if not keys_to_delete:
                return

            async with self.client.pipeline(transaction=True) as pipe:
                await pipe.delete(*keys_to_delete)
                await pipe.delete(index_key)
                await pipe.execute()

            logger.info(f"Invalidated {len(keys_to_delete)} keys for user {user_id} resource {resource}")

        except Exception as e:
            logger.error(f"Error invalidating cache for user {user_id}: {e}")


# Глобальный экземпляр для обратной совместимости (будет удален)
cache = LegacyRedisCache()
