from __future__ import annotations

from typing import Annotated, Optional, AsyncGenerator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
import redis.asyncio as aioredis
import httpx

from src.app.core.config import settings
from src.app.core.security import decode_token


# ===== Глобальные пулы соединений (инициализируются при старте) =====
_mongo_client: AsyncIOMotorClient | None = None
_redis_pool: aioredis.ConnectionPool | None = None


# ===== Инициализация и закрытие зависимостей =====
async def init_dependencies() -> None:
    """Инициализация пулов соединений при старте приложения."""
    global _mongo_client, _redis_pool

    # MongoDB
    _mongo_client = AsyncIOMotorClient(
        settings.MONGO_DSN,
        maxPoolSize=settings.MONGO_POOL_SIZE
    )

    # Redis
    _redis_pool = aioredis.ConnectionPool.from_url(
        settings.REDIS_URL,
        max_connections=settings.REDIS_POOL_SIZE
    )


async def close_dependencies() -> None:
    """Закрытие пулов соединений при завершении приложения."""
    global _mongo_client, _redis_pool

    if _mongo_client:
        _mongo_client.close()

    if _redis_pool:
        await _redis_pool.aclose()


# ===== Инфраструктурные зависимости =====
async def get_mongo_client() -> AsyncIOMotorClient:
    """Возвращает клиент MongoDB из пула."""
    if _mongo_client is None:
        raise RuntimeError("MongoDB client not initialized")
    return _mongo_client


async def get_mongo_db(
    client: Annotated[AsyncIOMotorClient, Depends(get_mongo_client)]
) -> AsyncIOMotorDatabase:
    """Возвращает базу данных MongoDB."""
    return client[settings.MONGO_DB]


async def get_redis_client() -> aioredis.Redis:
    """Возвращает клиент Redis из пула."""
    if _redis_pool is None:
        raise RuntimeError("Redis pool not initialized")
    return aioredis.Redis(connection_pool=_redis_pool)


async def get_http_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """Создает HTTP-клиент с настройками и request_id."""
    from src.app.core.logging import request_id_var

    request_id = request_id_var.get("system")

    headers = {"Accept": "application/json"}
    if request_id:
        headers["X-Request-ID"] = request_id

    async with httpx.AsyncClient(
        timeout=settings.HTTP_TIMEOUT,
        limits=httpx.Limits(
            max_connections=settings.HTTP_MAX_CONNECTIONS,
            max_keepalive_connections=5
        ),
        headers=headers
    ) as client:
        yield client


# ===== Зависимости для репозиториев =====
async def get_tasks_repo(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_mongo_db)]
):
    """Возвращает репозиторий задач."""
    from src.app.db.repositories import MotorTasksRepository
    return MotorTasksRepository(db["tasks"])


async def get_users_repo(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_mongo_db)]
):
    """Возвращает репозиторий пользователей."""
    from src.app.db.repositories import MotorUsersRepository
    return MotorUsersRepository(db["users"])


# ===== Зависимости для сервисов =====
async def get_cache_service(
    redis: Annotated[aioredis.Redis, Depends(get_redis_client)]
):
    """Возвращает сервис кеша."""
    from src.app.cache.redis import RedisCache
    return RedisCache(redis)


# ===== Зависимости для импортеров =====
async def get_nager_importer(
    http_client: Annotated[httpx.AsyncClient, Depends(get_http_client)]
):
    """Возвращает импортер праздников Nager."""
    from src.app.external.nager import NagerImporter
    return NagerImporter(http_client)


async def get_weather_importer(
    http_client: Annotated[httpx.AsyncClient, Depends(get_http_client)]
):
    """Возвращает импортер погоды."""
    from src.app.external.weather_open_meteo import WeatherImporter
    return WeatherImporter(http_client)


async def get_news_importer(
    http_client: Annotated[httpx.AsyncClient, Depends(get_http_client)]
):
    """Возвращает импортер новостей."""
    from src.app.external.news_spaceflight import NewsImporter
    return NewsImporter(http_client)


# ===== Аутентификация =====
bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
    users: Annotated["UsersRepository", Depends(get_users_repo)],
):
    """Получает текущего авторизованного пользователя."""
    from src.app.db.repositories import UsersRepository

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = decode_token(credentials.credentials)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    if payload is None or "sub" not in payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    user = await users.get_by_id(payload["sub"])
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    # Устанавливаем user_id в контекст для логирования
    from src.app.core.logging import user_id_var
    user_id_var.set(user["id"])

    return user


# ===== Вспомогательная функция для создания индексов MongoDB =====
async def create_mongo_indexes(db: AsyncIOMotorDatabase) -> None:
    """Создает необходимые индексы в MongoDB."""
    await db["users"].create_index("email", unique=True)
    await db["tasks"].create_index([("user_id", 1), ("date", 1)])
    await db["tasks"].create_index([("user_id", 1), ("type", 1)])
    await db["tasks"].create_index([("user_id", 1), ("meta.source_id", 1)], unique=True, sparse=True)
