# Часть 6 — Dependency Injection, фоновые задачи и финальный рефакторинг

## Цель проекта

Завершить архитектурное развитие backend-сервиса из **Проекта 5** тремя ключевыми улучшениями:
- **Полный переход на Dependency Injection (DI)** через FastAPI `Depends` для всех зависимостей
- **Реализация фоновых и периодических задач** для автоматизации (импорт, очистка, напоминания)
- **Финальный рефакторинг архитектуры** с разделением на слои и чистыми зависимостями

> В этой части проект становится production-ready: все зависимости управляются централизованно, автоматизация работает без ручного вмешательства, архитектура прозрачна и легко тестируется.

## Основные задачи проекта

1. **Перевести все зависимости на DI через `Depends`**:
   - MongoDB-клиент, Redis-клиент, HTTP-клиент
   - Репозитории, сервисы, импортеры
   - Убрать глобальные объекты и синглтоны
   
2. **Реализовать фоновые и периодические задачи**:
   - Автоматический импорт данных из внешних API (по расписанию)
   - Автоматическая очистка устаревших задач/событий
   - Напоминания о предстоящих событиях
   
3. **Провести финальный рефакторинг**:
   - Четкое разделение на слои (api, services, repositories, external)
   - Устранение циклических зависимостей
   - Централизация всех зависимостей в `core/deps.py`

## Исходные данные и источники

### Переменные окружения

К существующим из Части 5 добавляются:

**Фоновые задачи:**
- `SCHEDULER_ENABLED` — включить/отключить планировщик (по умолчанию `true`)
- `AUTO_IMPORT_ENABLED` — включить автоматический импорт (по умолчанию `false`)
- `AUTO_IMPORT_INTERVAL_MINUTES` — интервал автоматического импорта в минутах (по умолчанию `60`)
- `CLEANUP_ENABLED` — включить автоматическую очистку (по умолчанию `true`)
- `CLEANUP_INTERVAL_HOURS` — интервал очистки в часах (по умолчанию `24`)
- `CLEANUP_EXPIRED_DAYS` — удалять задачи старше N дней (по умолчанию `90`)
- `REMINDERS_ENABLED` — включить напоминания (по умолчанию `true`)
- `REMINDER_CHECK_INTERVAL_MINUTES` — интервал проверки напоминаний в минутах (по умолчанию `15`)
- `REMINDER_BEFORE_MINUTES` — напоминать за N минут до события (по умолчанию `30`)

**DI и архитектура:**
- `MONGO_POOL_SIZE` — размер пула соединений MongoDB (по умолчанию `10`)
- `REDIS_POOL_SIZE` — размер пула соединений Redis (по умолчанию `10`)

## Входные данные

### HTTP-запросы

Все HTTP-запросы обрабатываются через зависимости, внедренные через `Depends`.

### Фоновые задачи

Фоновые задачи запускаются автоматически при старте приложения (если `SCHEDULER_ENABLED=true`).

## Требования (ТЗ)

### Функциональные

#### Dependency Injection (DI)

**Реализовать в `src/app/core/deps.py`:**

1. **Зависимости для инфраструктуры:**
   - `get_mongo_client()` — возвращает `AsyncIOMotorClient` из пула соединений
   - `get_mongo_db()` — возвращает `AsyncIOMotorDatabase` (зависит от `get_mongo_client`)
   - `get_redis_client()` — возвращает `aioredis.Redis` из пула соединений
   - `get_http_client()` — возвращает `httpx.AsyncClient` с настройками (зависит от `request_id` из контекста)

2. **Зависимости для репозиториев:**
   - `get_tasks_repo()` — возвращает `TasksRepository` (зависит от `get_mongo_db`)
   - `get_users_repo()` — возвращает `UsersRepository` (зависит от `get_mongo_db`)

3. **Зависимости для сервисов:**
   - `get_cache_service()` — возвращает сервис кеша (зависит от `get_redis_client`)
   - `get_import_service()` — возвращает сервис импорта (зависит от `get_tasks_repo`, `get_http_client`)

4. **Зависимости для импортеров:**
   - `get_nager_importer()` — возвращает `NagerImporter` (зависит от `get_http_client`)
   - `get_weather_importer()` — возвращает `WeatherImporter` (зависит от `get_http_client`)
   - `get_news_importer()` — возвращает `NewsImporter` (зависит от `get_http_client`)

5. **Убрать глобальные объекты:**
   - Удалить глобальный `cache` из `src/app/cache/redis.py`
   - Удалить прямое создание импортеров в эндпоинтах (`NagerImporter()`, `WeatherImporter()`)
   - Все зависимости должны проходить через `Depends`

6. **Пул соединений:**
   - MongoDB и Redis должны использовать пулы соединений
   - Пул создается при старте приложения, закрывается при завершении
   - Размер пула настраивается через переменные окружения

#### Фоновые и периодические задачи

**Реализовать в `src/app/services/scheduler.py` и `src/app/services/background_tasks.py`:**

1. **Автоматический импорт (APScheduler):**
   - Задача запускается по расписанию (каждые N минут)
   - Импортирует данные из внешних API для всех активных пользователей
   - Логирует результаты импорта (количество импортированных записей)
   - Настраивается через `AUTO_IMPORT_ENABLED` и `AUTO_IMPORT_INTERVAL_MINUTES`

2. **Автоматическая очистка (APScheduler):**
   - Задача запускается по расписанию (каждые N часов)
   - Удаляет задачи со статусом `completed` старше N дней
   - Удаляет задачи с датой в прошлом (старше N дней)
   - Логирует количество удаленных записей
   - Настраивается через `CLEANUP_ENABLED`, `CLEANUP_INTERVAL_HOURS`, `CLEANUP_EXPIRED_DAYS`

3. **Напоминания (APScheduler):**
   - Задача запускается по расписанию (каждые N минут)
   - Проверяет задачи с датой в ближайшие N минут
   - Логирует напоминания (в production можно отправлять email/push)
   - Настраивается через `REMINDERS_ENABLED`, `REMINDER_CHECK_INTERVAL_MINUTES`, `REMINDER_BEFORE_MINUTES`

4. **Инициализация планировщика:**
   - Использовать `AsyncIOScheduler` из `apscheduler`
   - Запускать через `lifespan` в `main.py`
   - Корректно останавливать при завершении приложения (`scheduler.shutdown()`)

5. **Защита от дублирования:**
   - При запуске нескольких воркеров задачи не должны дублироваться
   - Использовать проверку через Redis-блокировку или переменную окружения `SCHEDULER_WORKER_ID`

#### Финальный рефакторинг архитектуры

**Разделение на слои:**

1. **Слой API (`src/app/api/`):**
   - Только обработка HTTP-запросов и ответов
   - Валидация входных данных (Pydantic-схемы)
   - Вызов сервисов через зависимости
   - Не содержит бизнес-логику

2. **Слой сервисов (`src/app/services/`):**
   - Бизнес-логика приложения
   - Оркестрация работы репозиториев и внешних сервисов
   - Не зависит от API-слоя

3. **Слой репозиториев (`src/app/db/repositories.py`):**
   - Работа с базой данных
   - Абстракция над MongoDB
   - Не зависит от сервисов и API

4. **Слой внешних интеграций (`src/app/external/`):**
   - Работа с внешними API
   - Нормализация данных
   - Не зависит от других слоев

5. **Слой зависимостей (`src/app/core/deps.py`):**
   - Централизованное управление всеми зависимостями
   - Фабрики для создания объектов
   - Не содержит бизнес-логику

### Нефункциональные

- **Асинхронность**: все зависимости и задачи — асинхронные
- **Производительность**: пулы соединений для MongoDB и Redis
- **Обработка ошибок**:
  - Ошибки в фоновых задачах не должны прерывать работу приложения
  - Все ошибки логируются через структурированное логирование
- **Тестируемость**: все зависимости можно подменить через `app.dependency_overrides`
- **Код-стайл**: ruff (PEP 8), явная типизация

## Выходные данные

### Логи фоновых задач

**Пример автоматического импорта:**
```json
{"time":"2025-01-20T10:00:00.000Z","level":"INFO","request_id":"system","user_id":"system","message":"Auto-import completed: imported 15 tasks from 3 users","logger":"scheduler"}
```

**Пример автоматической очистки:**
```json
{"time":"2025-01-20T02:00:00.000Z","level":"INFO","request_id":"system","user_id":"system","message":"Cleanup completed: removed 42 expired tasks","logger":"scheduler"}
```

**Пример напоминания:**
```json
{"time":"2025-01-20T14:30:00.000Z","level":"INFO","request_id":"system","user_id":"66cf1a8e-1234-5678-90ab-cdef12345678","message":"Reminder: 'Встреча с куратором' in 30 minutes","logger":"scheduler"}
```

## Детализация файлов

### 1. `src/app/core/config.py`

**Что добавить в класс `Settings`:**

```python
# Фоновые задачи
SCHEDULER_ENABLED: bool = os.getenv("SCHEDULER_ENABLED", "true").lower() == "true"
AUTO_IMPORT_ENABLED: bool = os.getenv("AUTO_IMPORT_ENABLED", "false").lower() == "true"
AUTO_IMPORT_INTERVAL_MINUTES: int = int(os.getenv("AUTO_IMPORT_INTERVAL_MINUTES", "60"))
CLEANUP_ENABLED: bool = os.getenv("CLEANUP_ENABLED", "true").lower() == "true"
CLEANUP_INTERVAL_HOURS: int = int(os.getenv("CLEANUP_INTERVAL_HOURS", "24"))
CLEANUP_EXPIRED_DAYS: int = int(os.getenv("CLEANUP_EXPIRED_DAYS", "90"))
REMINDERS_ENABLED: bool = os.getenv("REMINDERS_ENABLED", "true").lower() == "true"
REMINDER_CHECK_INTERVAL_MINUTES: int = int(os.getenv("REMINDER_CHECK_INTERVAL_MINUTES", "15"))
REMINDER_BEFORE_MINUTES: int = int(os.getenv("REMINDER_BEFORE_MINUTES", "30"))

# Пул соединений
MONGO_POOL_SIZE: int = int(os.getenv("MONGO_POOL_SIZE", "10"))
REDIS_POOL_SIZE: int = int(os.getenv("REDIS_POOL_SIZE", "10"))
```

### 2. `src/app/core/deps.py`

**Назначение:** централизованное управление всеми зависимостями

**Что реализовать:**

1. **Пул соединений MongoDB:**
   - Глобальная переменная для хранения клиента (создается при старте)
   - Функция `get_mongo_client()` — возвращает клиент из пула
   - Функция `get_mongo_db()` — возвращает базу данных (зависит от `get_mongo_client`)

2. **Пул соединений Redis:**
   - Глобальная переменная для хранения пула соединений
   - Функция `get_redis_client()` — возвращает клиент из пула

3. **HTTP-клиент:**
   - Функция `get_http_client()` — создает `httpx.AsyncClient` с настройками
   - Извлекает `request_id` из `contextvars` (если доступен)
   - Передает `request_id` в заголовки запросов

4. **Репозитории:**
   - `get_tasks_repo()` — возвращает `MotorTasksRepository` (зависит от `get_mongo_db`)
   - `get_users_repo()` — возвращает `MotorUsersRepository` (зависит от `get_mongo_db`)

5. **Сервисы:**
   - `get_cache_service()` — возвращает сервис кеша (зависит от `get_redis_client`)
   - `get_import_service()` — возвращает функцию `execute_import` (зависит от репозиториев и HTTP-клиента)

6. **Импортеры:**
   - `get_nager_importer()` — возвращает `NagerImporter` (зависит от `get_http_client`)
   - `get_weather_importer()` — возвращает `WeatherImporter` (зависит от `get_http_client`)
   - `get_news_importer()` — возвращает `NewsImporter` (зависит от `get_http_client`)

**Примерная структура:**

```python
from typing import Annotated
from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
import redis.asyncio as aioredis
import httpx

from src.app.core.config import settings
from src.app.core.logging import request_id_var
from src.app.db.repositories import TasksRepository, UsersRepository, MotorTasksRepository, MotorUsersRepository
from src.app.cache.redis import RedisCache
from src.app.external.nager import NagerImporter
from src.app.external.weather_open_meteo import WeatherImporter
from src.app.external.news_spaceflight import NewsImporter

# Глобальные пулы соединений (инициализируются при старте)
_mongo_client: AsyncIOMotorClient | None = None
_redis_pool: aioredis.ConnectionPool | None = None

async def init_dependencies():
    """Инициализация пулов соединений при старте приложения."""
    global _mongo_client, _redis_pool
    
    # MongoDB
    _mongo_client = AsyncIOMotorClient(
        settings.MONGO_URI,
        maxPoolSize=settings.MONGO_POOL_SIZE
    )
    
    # Redis
    _redis_pool = aioredis.ConnectionPool.from_url(
        settings.REDIS_URL,
        max_connections=settings.REDIS_POOL_SIZE
    )

async def close_dependencies():
    """Закрытие пулов соединений при завершении приложения."""
    global _mongo_client, _redis_pool
    
    if _mongo_client:
        _mongo_client.close()
    
    if _redis_pool:
        await _redis_pool.aclose()

async def get_mongo_client() -> AsyncIOMotorClient:
    """Возвращает клиент MongoDB из пула."""
    if _mongo_client is None:
        raise RuntimeError("MongoDB client not initialized")
    return _mongo_client

async def get_mongo_db(
    client: Annotated[AsyncIOMotorClient, Depends(get_mongo_client)]
) -> AsyncIOMotorDatabase:
    """Возвращает базу данных MongoDB."""
    return client[settings.MONGO_DB_NAME]

async def get_redis_client() -> aioredis.Redis:
    """Возвращает клиент Redis из пула."""
    if _redis_pool is None:
        raise RuntimeError("Redis pool not initialized")
    return aioredis.Redis(connection_pool=_redis_pool)

async def get_http_client() -> httpx.AsyncClient:
    """Создает HTTP-клиент с настройками и request_id."""
    request_id = request_id_var.get("system")
    
    headers = {"Accept": "application/json"}
    if request_id:
        headers["X-Request-ID"] = request_id
    
    return httpx.AsyncClient(
        timeout=settings.HTTP_TIMEOUT,
        limits=httpx.Limits(
            max_connections=settings.HTTP_MAX_CONNECTIONS,
            max_keepalive_connections=5
        ),
        headers=headers
    )

async def get_tasks_repo(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_mongo_db)]
) -> TasksRepository:
    """Возвращает репозиторий задач."""
    return MotorTasksRepository(db["tasks"])

async def get_users_repo(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_mongo_db)]
) -> UsersRepository:
    """Возвращает репозиторий пользователей."""
    return MotorUsersRepository(db["users"])

async def get_cache_service(
    redis: Annotated[aioredis.Redis, Depends(get_redis_client)]
) -> RedisCache:
    """Возвращает сервис кеша."""
    return RedisCache(redis)

# ... аналогично для импортеров и других зависимостей
```

### 3. `src/app/services/scheduler.py`

**Назначение:** инициализация и управление планировщиком задач

**Что реализовать:**

1. **Класс `TaskScheduler`:**
   - Создает и управляет `AsyncIOScheduler`
   - Методы для добавления задач
   - Методы для запуска и остановки

2. **Инициализация задач:**
   - Автоматический импорт (если `AUTO_IMPORT_ENABLED=true`)
   - Автоматическая очистка (если `CLEANUP_ENABLED=true`)
   - Напоминания (если `REMINDERS_ENABLED=true`)

**Примерная структура:**

```python
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from src.app.core.config import settings
from src.app.services.background_tasks import (
    auto_import_task,
    cleanup_expired_tasks,
    check_reminders
)

logger = logging.getLogger("scheduler")

class TaskScheduler:
    """Планировщик фоновых задач."""
    
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
    
    def setup_tasks(self):
        """Настройка задач в планировщике."""
        # Автоматический импорт
        if settings.AUTO_IMPORT_ENABLED:
            self.scheduler.add_job(
                auto_import_task,
                IntervalTrigger(minutes=settings.AUTO_IMPORT_INTERVAL_MINUTES),
                id="auto_import",
                name="Автоматический импорт данных",
                replace_existing=True
            )
            logger.info("Auto-import task scheduled")
        
        # Автоматическая очистка
        if settings.CLEANUP_ENABLED:
            self.scheduler.add_job(
                cleanup_expired_tasks,
                IntervalTrigger(hours=settings.CLEANUP_INTERVAL_HOURS),
                id="cleanup",
                name="Автоматическая очистка устаревших задач",
                replace_existing=True
            )
            logger.info("Cleanup task scheduled")
        
        # Напоминания
        if settings.REMINDERS_ENABLED:
            self.scheduler.add_job(
                check_reminders,
                IntervalTrigger(minutes=settings.REMINDER_CHECK_INTERVAL_MINUTES),
                id="reminders",
                name="Проверка напоминаний",
                replace_existing=True
            )
            logger.info("Reminders task scheduled")
    
    def start(self):
        """Запуск планировщика."""
        if settings.SCHEDULER_ENABLED:
            self.setup_tasks()
            self.scheduler.start()
            logger.info("Scheduler started")
    
    def shutdown(self):
        """Остановка планировщика."""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Scheduler stopped")

# Глобальный экземпляр
scheduler = TaskScheduler()
```

### 4. `src/app/services/background_tasks.py`

**Назначение:** реализация фоновых задач

**Что реализовать:**

1. **`auto_import_task()`:**
   - Получает список активных пользователей из БД
   - Для каждого пользователя выполняет импорт из внешних API
   - Логирует результаты

2. **`cleanup_expired_tasks()`:**
   - Находит задачи со статусом `completed` старше N дней
   - Находит задачи с датой в прошлом (старше N дней)
   - Удаляет найденные задачи
   - Логирует количество удаленных записей

3. **`check_reminders()`:**
   - Находит задачи с датой в ближайшие N минут
   - Логирует напоминания для каждой задачи
   - В production можно добавить отправку email/push

**Примерная структура:**

```python
import logging
from datetime import datetime, timedelta

from src.app.core.config import settings
from src.app.db.mongo import get_mongo_db
from src.app.db.repositories import TasksRepository, MotorTasksRepository

logger = logging.getLogger("scheduler")

async def auto_import_task():
    """Автоматический импорт данных из внешних API."""
    try:
        # Получаем зависимости
        db = await get_mongo_db()
        tasks_repo = MotorTasksRepository(db["tasks"])
        users_repo = MotorUsersRepository(db["users"])
        
        # Получаем список активных пользователей
        # (можно добавить поле last_active или использовать всех)
        users = await users_repo.list_all()
        
        imported_count = 0
        for user in users:
            # Здесь можно реализовать логику импорта для каждого пользователя
            # Например, импорт погоды для дефолтных координат
            # Или импорт новостей по подпискам пользователя
            pass
        
        logger.info(f"Auto-import completed: imported {imported_count} tasks from {len(users)} users")
    except Exception as e:
        logger.error(f"Auto-import failed: {e}", exc_info=True)

async def cleanup_expired_tasks():
    """Автоматическая очистка устаревших задач."""
    try:
        db = await get_mongo_db()
        tasks_repo = MotorTasksRepository(db["tasks"])
        
        cutoff_date = datetime.utcnow() - timedelta(days=settings.CLEANUP_EXPIRED_DAYS)
        
        # Удаляем завершенные задачи старше N дней
        deleted_completed = await tasks_repo.delete_many(
            status="completed",
            date_lt=cutoff_date
        )
        
        # Удаляем задачи с датой в прошлом (старше N дней)
        deleted_expired = await tasks_repo.delete_many(
            date_lt=cutoff_date
        )
        
        total_deleted = deleted_completed + deleted_expired
        logger.info(f"Cleanup completed: removed {total_deleted} expired tasks")
    except Exception as e:
        logger.error(f"Cleanup failed: {e}", exc_info=True)

async def check_reminders():
    """Проверка напоминаний о предстоящих событиях."""
    try:
        db = await get_mongo_db()
        tasks_repo = MotorTasksRepository(db["tasks"])
        
        now = datetime.utcnow()
        reminder_time = now + timedelta(minutes=settings.REMINDER_BEFORE_MINUTES)
        
        # Находим задачи с датой в ближайшие N минут
        upcoming_tasks = await tasks_repo.find_upcoming(
            date_from=now,
            date_to=reminder_time
        )
        
        for task in upcoming_tasks:
            logger.info(
                f"Reminder: '{task['title']}' in {settings.REMINDER_BEFORE_MINUTES} minutes",
                extra={"user_id": task["user_id"], "task_id": task["id"]}
            )
        
        if upcoming_tasks:
            logger.info(f"Reminders checked: {len(upcoming_tasks)} tasks found")
    except Exception as e:
        logger.error(f"Reminders check failed: {e}", exc_info=True)
```

### 5. `src/app/cache/redis.py`

**Что изменить:**

- Убрать глобальный экземпляр `cache`
- Класс `RedisCache` должен принимать `aioredis.Redis` в конструкторе
- Использовать через зависимость `get_cache_service()`

**Примерная структура:**

```python
import json
from typing import Optional
import redis.asyncio as aioredis

from src.app.core.config import settings

class RedisCache:
    """Клиент для работы с Redis."""
    
    def __init__(self, client: aioredis.Redis):
        self.client = client
    
    # ... остальные методы без изменений
```

### 6. `src/app/external/*.py`

**Что изменить:**

- Все импортеры должны принимать `httpx.AsyncClient` в конструкторе
- Убрать создание HTTP-клиента внутри импортеров
- Использовать через зависимость `get_http_client()`

**Примерная структура:**

```python
import httpx
from typing import Any

class NagerImporter:
    """Импортер праздников из Nager.Date API."""
    
    def __init__(self, http_client: httpx.AsyncClient):
        self.client = http_client
    
    async def fetch_raw(self, country: str, year: int) -> list[dict]:
        """Получает список праздников."""
        url = f"https://date.nager.at/api/v3/PublicHolidays/{year}/{country.upper()}"
        response = await self.client.get(url)
        response.raise_for_status()
        return response.json()
    
    # ... остальные методы
```

### 7. `src/app/api/tasks.py` и `src/app/api/importers.py`

**Что изменить:**

- Все зависимости получать через `Depends`
- Убрать прямое создание объектов (`NagerImporter()`, `WeatherImporter()`)
- Использовать зависимости из `core/deps.py`

**Пример:**

```python
from src.app.core.deps import (
    get_tasks_repo,
    get_nager_importer,
    get_weather_importer,
    get_news_importer,
    get_import_service
)

@router.post("/nager")
async def import_nager(
    request: Request,
    country: Annotated[str, Query(...)],
    year: Annotated[int, Query(...)],
    tasks: TasksRepository = Depends(get_tasks_repo),
    importer: NagerImporter = Depends(get_nager_importer),
    user=Depends(get_current_user),
):
    # ... логика импорта
```

### 8. `src/app/main.py`

**Что изменить:**

1. **Инициализация зависимостей:**
   - Вызвать `init_dependencies()` при старте
   - Вызвать `close_dependencies()` при завершении

2. **Инициализация планировщика:**
   - Импортировать `scheduler` из `services/scheduler.py`
   - Запустить планировщик при старте (если `SCHEDULER_ENABLED=true`)
   - Остановить планировщик при завершении

**Примерная структура:**

```python
from contextlib import asynccontextmanager
from src.app.core.deps import init_dependencies, close_dependencies
from src.app.services.scheduler import scheduler

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await init_dependencies()
    scheduler.start()
    yield
    # Shutdown
    scheduler.shutdown()
    await close_dependencies()

app = FastAPI(
    title="Student Planner API",
    version="0.3.0",
    lifespan=lifespan,
    # ...
)
```

### 9. `src/app/db/mongo.py`

**Что изменить:**

- Убрать глобальные функции `init_mongo()` и `close_mongo()`
- Инициализация через `init_dependencies()` в `core/deps.py`
- Индексы создавать при первом подключении к БД

## Эндпоинты и примеры

### Проверка работы DI

Все эндпоинты работают через зависимости, внедренные через `Depends`. Это позволяет легко тестировать и подменять зависимости.

### Проверка работы фоновых задач

**Логи автоматического импорта:**
```json
{"time":"2025-01-20T10:00:00.000Z","level":"INFO","request_id":"system","user_id":"system","message":"Auto-import completed: imported 15 tasks from 3 users","logger":"scheduler"}
```

**Логи автоматической очистки:**
```json
{"time":"2025-01-20T02:00:00.000Z","level":"INFO","request_id":"system","user_id":"system","message":"Cleanup completed: removed 42 expired tasks","logger":"scheduler"}
```

**Логи напоминаний:**
```json
{"time":"2025-01-20T14:30:00.000Z","level":"INFO","request_id":"system","user_id":"66cf1a8e-1234-5678-90ab-cdef12345678","message":"Reminder: 'Встреча с куратором' in 30 minutes","logger":"scheduler"}
```

## План работ (чек-лист)

### Этап 1: Подготовка инфраструктуры
- [ ] 1.1. Добавить `apscheduler` в `requirements.txt`
- [ ] 1.2. Расширить `src/app/core/config.py` параметрами фоновых задач и пулов соединений
- [ ] 1.3. Обновить `.env.example` с новыми переменными окружения

### Этап 2: Dependency Injection
- [ ] 2.1. Создать `src/app/core/deps.py` с централизованными зависимостями
- [ ] 2.2. Реализовать пулы соединений для MongoDB и Redis
- [ ] 2.3. Реализовать зависимости для репозиториев
- [ ] 2.4. Реализовать зависимости для сервисов
- [ ] 2.5. Реализовать зависимости для импортеров
- [ ] 2.6. Обновить `src/app/cache/redis.py` для работы через DI
- [ ] 2.7. Обновить все импортеры для работы через DI
- [ ] 2.8. Обновить все эндпоинты для использования зависимостей из `deps.py`
- [ ] 2.9. Убрать глобальные объекты и прямое создание объектов

### Этап 3: Фоновые задачи
- [ ] 3.1. Создать `src/app/services/scheduler.py` с классом `TaskScheduler`
- [ ] 3.2. Создать `src/app/services/background_tasks.py` с реализацией задач
- [ ] 3.3. Реализовать `auto_import_task()` для автоматического импорта
- [ ] 3.4. Реализовать `cleanup_expired_tasks()` для автоматической очистки
- [ ] 3.5. Реализовать `check_reminders()` для напоминаний
- [ ] 3.6. Интегрировать планировщик в `main.py` через `lifespan`
- [ ] 3.7. Добавить методы в репозитории для поддержки фоновых задач (если нужно)

### Этап 4: Финальный рефакторинг
- [ ] 4.1. Проверить разделение на слои (api, services, repositories, external)
- [ ] 4.2. Устранить циклические зависимости
- [ ] 4.3. Убедиться, что все зависимости проходят через `core/deps.py`
- [ ] 4.4. Обновить `src/app/db/mongo.py` для работы через DI

### Этап 5: Тестирование и документация
- [ ] 5.1. Протестировать работу всех зависимостей через DI
- [ ] 5.2. Протестировать работу фоновых задач (автоимпорт, очистка, напоминания)
- [ ] 5.3. Проверить логи фоновых задач
- [ ] 5.4. Обновить README с описанием DI, фоновых задач и архитектуры
- [ ] 5.5. Добавить примеры использования зависимостей в тестах
- [ ] 5.6. Обновить документацию API (Swagger) с учетом новых зависимостей

## Архитектура и слои

```
project_root/
├── src/
│   └── app/
│       ├── main.py                    # Инициализация DI и планировщика
│       ├── core/
│       │   ├── config.py               # Добавить параметры фоновых задач
│       │   ├── deps.py                 # НОВОЕ: централизованные зависимости
│       │   ├── logging.py
│       │   ├── security.py
│       │   └── http.py
│       ├── middleware/
│       │   └── request_id.py
│       ├── cache/
│       │   ├── redis.py                # Обновить: работа через DI
│       │   ├── service.py
│       │   └── keys.py
│       ├── db/
│       │   ├── mongo.py                # Обновить: убрать глобальные функции
│       │   └── repositories.py
│       ├── models/
│       │   ├── users.py
│       │   └── tasks.py
│       ├── api/
│       │   ├── auth.py                 # Обновить: использовать DI
│       │   ├── tasks.py                # Обновить: использовать DI
│       │   └── importers.py            # Обновить: использовать DI
│       ├── services/
│       │   ├── scheduler.py            # НОВОЕ: планировщик задач
│       │   ├── background_tasks.py     # НОВОЕ: реализация фоновых задач
│       │   └── import_service.py
│       └── external/
│           ├── base.py
│           ├── nager.py                # Обновить: работа через DI
│           ├── weather_open_meteo.py   # Обновить: работа через DI
│           └── news_spaceflight.py     # Обновить: работа через DI
├── requirements.txt                    # Добавить apscheduler
└── README.md                           # Обновить
```
