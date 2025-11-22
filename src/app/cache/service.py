from typing import Optional
from fastapi import Request

from src.app.cache.redis import cache
from src.app.core.config import settings
from src.app.cache.keys import make_cache_key


async def get_cached_response(
        request: Request,
        user_id: str,
        method: str,
        path: str,
        query_params: dict,
        ttl: int,
        force_refresh: bool = False
) -> tuple[Optional[dict], bool]:
    """
    Получает кешированный ответ.

    Returns:
        (cached_value, is_hit)
    """
    try:
        if force_refresh or not settings.CACHE_ENABLED:
            return None, False
            
        cache_key = make_cache_key(user_id, method, path, query_params)
        cached_data = await cache.get(cache_key)
        
        if cached_data is not None:
            return cached_data, True
        return None, False
    except Exception:
        # Фоллбек: продолжаем без кеша
        return None, False


async def set_cached_response(
        user_id: str,
        method: str,
        path: str,
        query_params: dict,
        value: dict,
        ttl: int,
        resource: str = "tasks"
):
    """Сохраняет ответ в кеш."""
    try:
        cache_key = make_cache_key(user_id, method, path, query_params)
        await cache.set(cache_key, value, ttl, user_id, resource)
    except Exception:
        # Фоллбек: игнорируем ошибки кеша
        pass


async def invalidate_user_cache(user_id: str, resource: str = "tasks"):
    """Инвалидирует кеш пользователя."""
    await cache.invalidate_user_cache(user_id, resource)
