from typing import Any, Callable, Optional
from functools import wraps

from fastapi import Request

from src.app.cache.redis import cache
from src.app.core.config import settings


async def get_cached_response(
        request: Request,
        cache_key: str,
        ttl: int,
        force_refresh: bool = False
) -> tuple[Optional[dict], bool]:
    """
    Получает кешированный ответ.

    Returns:
        (cached_value, is_hit)
    """
    try:
        if force_refresh:
            return None, False
        cached_data = await cache.get(cache_key)
        if cached_data is not None:
            return cached_data, True

        return None, False

    except Exception:
        print("Ошибка. Продолжаем без кэша")
        return None, False


async def set_cached_response(cache_key: str, value: dict, ttl: int):
    """Сохраняет ответ в кеш."""
    try:
        await cache.set(cache_key, value, ttl)
        return "Значение сохранено"

    except Exception:
        return "Не удалось сохранить значение"
