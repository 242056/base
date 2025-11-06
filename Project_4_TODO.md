# Часть 4 — Middleware-трассировка и Redis-кеш

## Цель проекта

Добавить в backend-сервис из **Проекта 3**:
- **Middleware-трассировку** для каждого HTTP-запроса (корреляция через `X-Request-ID`, замер времени выполнения)
- **Redis-кеш** для ускорения работы GET-эндпоинтов (cache-aside с TTL)
- **Проброс корреляционного ID** во внешние HTTP-вызовы для сквозной трассировки

> В этой части добавляются базовые инструменты для мониторинга и оптимизации производительности.

## Основные задачи проекта

1. **Реализовать Request Tracing Middleware** для генерации/проброса `X-Request-ID` и замера времени
2. **Интегрировать Redis** для кеширования ответов GET-эндпоинтов
3. **Модифицировать HTTP-клиент** для автоматического проброса корреляционного ID
4. **Добавить кеш-слой** с поддержкой TTL и cache-aside паттерна

## Исходные данные и источники

### Redis

**Запусти Redis локально во время разработки**

### Переменные окружения

К существующим из Части 3 добавляются:
- `REDIS_URL` — строка подключения к Redis (по умолчанию `redis://localhost:6379/0`)
- `APP_NAME` — имя приложения для префиксов кеша (по умолчанию `studplanner`)
- `APP_ENV` — окружение: `dev`/`test`/`prod` (по умолчанию `dev`)
- `CACHE_ENABLED` — включить/отключить кеш (по умолчанию `true`)
- `CACHE_TTL_TASKS_SECONDS` — TTL для кеша GET `/tasks` (по умолчанию 900 секунд = 15 минут)

## Входные данные

### HTTP-заголовки

- `X-Request-ID` (опциональный) — корреляционный ID запроса
  - Если передан — используется как есть
  - Если не передан — генерируется UUID4
  - Пробрасывается в ответ и во все внешние вызовы

- `Cache-Control: no-cache` (опциональный)
  - При наличии — кеш игнорируется, запрос обрабатывается заново

### Эндпоинты для кеширования

- **GET `/tasks`** — список задач пользователя 

> **Примечание:** В этой части достаточно кешировать GET `/tasks`. Дополнительные эндпоинты для превью импорта будут реализованы позже. Все **не-GET** запросы (создание/изменение/удаление) кеш **не используют**.

## Требования (ТЗ)

### Функциональные

#### Middleware-трассировка

**Реализовать в `src/app/middleware/request_id.py`:**

1. **Генерация/проброс Request ID:**
   - Для каждого запроса читать `X-Request-ID` из заголовков
   - Если заголовка нет — сгенерировать UUID4
   - Сохранить ID в `request.state.request_id`
   - Добавить `X-Request-ID` в заголовки ответа

2. **Тайминг запроса:**
   - Измерить время обработки запроса (в миллисекундах)
   - Добавить в заголовки ответа `X-Response-Time` (в ms)
   - Использовать `time.perf_counter()` или `time.time()` для измерения

3. **Проброс Request ID в состояния:**
   - ID должен быть доступен через `request.state.request_id`
   - Использовать для корреляции запросов между сервисами

#### Redis-кеш (cache-aside)

**Реализовать в `src/app/cache/`:**
- `redis.py` — клиент для работы с Redis
- `service.py` — сервис для работы с кешом

**Формат ключей кеша:**
```
cache:{app_env}:{user_id}:{method}:{path}:{query_hash}
```

Где:
- `app_env` — значение `APP_ENV`
- `user_id` — ID пользователя (если анонимный — `anon`)
- `method` — HTTP-метод (GET)
- `path` — путь запроса
- `query_hash` — SHA256 от отсортированных query-параметров

**Поведение кеша:**
1. При запросе проверять ключ в Redis
2. Если есть (`cache-hit`) — вернуть значение, добавить заголовок `X-Cache-Hit: true`
3. Если нет (`cache-miss`) — обработать запрос, сохранить в кеш, вернуть клиенту с `X-Cache-Hit: false`
4. Если `Cache-Control: no-cache` — всегда пропускать кеш

**TTL (в секундах):**
- Tasks: 900 (15 минут)

#### Проброс корреляции в httpx

**Модифицировать `src/app/core/http.py`:**

HTTP-клиент должен автоматически добавлять `X-Request-ID` в заголовки всех исходящих запросов.

**Подход:**
- Передавать `request.state.request_id` в фабрику клиента
- Настраивать заголовок при создании клиента или через перехватчик

### Нефункциональные

- **Асинхронность**: Redis-операции через `redis.asyncio`
- **Обработка ошибок**:
  - Отказ Redis — продолжать без кеша (fallback)
  - При `CACHE_ENABLED=false` — кеш не используется
- **Валидация**: проверка конфигурации при старте приложения
- **Код-стайл**: ruff (PEP 8)

## Выходные данные

### HTTP-заголовки в ответе

Все ответы содержат:
- `X-Request-ID` — корреляционный ID запроса (UUID4 или переданный клиентом)
- `X-Response-Time` — время обработки запроса в миллисекундах

Для кешированных эндпоинтов дополнительно:
- `X-Cache-Hit: true|false` — информация о попадании в кеш

## Детализация файлов

### 1. `src/app/core/config.py`

**Что добавить в класс `Settings`:**

```python
@dataclass(frozen=True)
class Settings:
    # ... существующие поля ...
    
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    APP_NAME: str = os.getenv("APP_NAME", "studplanner")
    APP_ENV: str = os.getenv("APP_ENV", "dev")
    CACHE_ENABLED: bool = os.getenv("CACHE_ENABLED", "true").lower() == "true"
    
    # TTL для кеша GET /tasks (в секундах)
    CACHE_TTL_TASKS_SECONDS: int = int(os.getenv("CACHE_TTL_TASKS_SECONDS", "900"))
```

### 2. `src/app/middleware/__init__.py`

**Создать файл.**

### 3. `src/app/middleware/request_id.py`

**Назначение:** Middleware для обработки Request ID и тайминга

Требования к поведению:
- Читать `X-Request-ID` из входящего запроса; если отсутствует — генерировать UUID4.
- Сохранить идентификатор в `request.state.request_id` для дальнейшего использования.
- Замерять время обработки запроса и добавлять заголовок ответа `X-Response-Time` (в миллисекундах).
- Пробрасывать `X-Request-ID` в заголовок ответа.

```python
import time
import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class RequestTracingMiddleware(BaseHTTPMiddleware):
    """Middleware для трассировки запросов."""
    
    async def dispatch(self, request: Request, call_next):
        # Читаем или генерируем Request ID

        
        # Сохраняем в request.state для использования в маршрутах

        # Измеряем время обработки (до выполнения маршрута)

        
        # Обрабатываем запрос (вызываем следующий middleware или маршрут)

        # Вычисляем длительность в миллисекундах

        # Добавляем заголовки в ответ
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time"] = str(duration_ms)
        
        return response
```

### 4. `src/app/cache/__init__.py`

**Создать файл.**

### 5. `src/app/cache/redis.py`

**Назначение:** клиент для работы с Redis

Ожидаемая структура:
- Класс `RedisCache` с методами: `connect()`, `disconnect()`, `get(key)`, `set(key, value, ttl)` и вспомогательный генератор ключей.
- Ключ кеша формата: `cache:{APP_ENV}:{user_id}:{method}:{path}:{query_hash}`.
- `query_hash` — устойчивый хеш отсортированных query-параметров.
- При ошибках Redis — выполнять «мягкий» fallback (работать без кеша).
- Учитывать флаг `CACHE_ENABLED` для полного отключения кеша.

```python
import hashlib
import json
from typing import Any, Optional

import redis.asyncio as aioredis

from src.app.core.config import settings


class RedisCache:
    """Клиент для работы с Redis."""
    
    def __init__(self):
        self.client: Optional[aioredis.Redis] = None
    
    async def connect(self):
        """Подключение к Redis."""
        pass
    async def disconnect(self):
        """Отключение от Redis."""
        pass
    
    def _make_key(self, user_id: str, method: str, path: str, query_params: dict) -> str:
        """Формирует ключ кеша."""
        # Сортируем query-параметры для стабильности
        sorted_params = sorted(query_params.items())
        query_str = "&".join(f"{k}={v}" for k, v in sorted_params)
        query_hash = hashlib.sha256(query_str.encode()).hexdigest()[:16]
        
        return f"cache:{settings.APP_ENV}:{user_id}:{method}:{path}:{query_hash}"
    
    async def get(self, key: str) -> Optional[dict]:
        """Получает значение из кеша."""
        pass
    
    async def set(self, key: str, value: dict, ttl: int):
        """Сохраняет значение в кеш с TTL."""
        pass


# Глобальный экземпляр
cache = RedisCache()
```

### 6. `src/app/cache/service.py`

**Назначение:** сервис для работы с кешом (decorator/dependency)

**Примерная структура:**

```python
from typing import Any, Callable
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
    pass


async def set_cached_response(cache_key: str, value: dict, ttl: int):
    """Сохраняет ответ в кеш."""
    await cache.set(cache_key, value, ttl)
```

### 7. `src/app/core/http.py`

**Что изменить:**

- Фабрика HTTP-клиента должна поддерживать опциональный параметр `request_id`.
- Если `request_id` передан, он должен автоматически добавляться в заголовок `X-Request-ID` всех исходящих запросов.
- Сохранить текущие таймауты и лимиты соединений.

```python
import httpx

from src.app.core.config import settings

def create_http_client(request_id: str = None) -> httpx.AsyncClient:
    """
    Создает настроенный HTTP-клиент с таймаутами и лимитами.
    
    Args:
        request_id: X-Request-ID для проброса во внешние вызовы
    """
    headers = {"Accept": "application/json"}
    
    if request_id:
        headers["X-Request-ID"] = request_id
    
    return httpx.AsyncClient(
        ...
    )
```

### 8. `src/app/main.py`

**Что добавить:**

1. Подключить `RequestTracingMiddleware` к приложению.
2. На событие `startup` — инициализировать подключение к Redis-кешу.
3. На событие `shutdown` — корректно закрывать подключение к Redis.
4. Сохранить существующую логику инициализации/закрытия Mongo при необходимости.

```python
from src.app.middleware.request_id import RequestTracingMiddleware
from src.app.cache.redis import cache

# ... существующий код ...

app.add_middleware(RequestTracingMiddleware)

# ... существующий код ...

@app.on_event("startup")
async def on_startup() -> None:
    await cache.connect()
    if os.getenv("DISABLE_MONGO_STARTUP") != "1":
        await init_mongo(app)


@app.on_event("shutdown")
async def on_shutdown() -> None:
    await cache.disconnect()
    if os.getenv("DISABLE_MONGO_STARTUP") != "1":
        await close_mongo(app)
```

### 9. `src/app/api/tasks.py`

**Что изменить:**

Добавить кеширование для GET `/tasks`:

Добавить кеширование для GET `/tasks` по схеме:
- Определить, запрошен ли обход кеша по заголовку `Cache-Control: no-cache`.
- Сформировать ключ кеша из метода, пути, `user_id` и отсортированных query-параметров (с хешем).
- Попробовать получить значение из кеша; при попадании — вернуть его и выставить `X-Cache-Hit: true`.
- При промахе — выполнить запрос к репозиторию, обработать отсутствие результатов, сохранить в кеш с TTL и вернуть ответ с `X-Cache-Hit: false`.

```python
from fastapi import Request
from fastapi.responses import JSONResponse
from src.app.cache.service import get_cached_response, set_cached_response
from src.app.cache.redis import cache
from src.app.core.config import settings

@router.get("", response_model=list[TaskOut])
async def list_tasks(
    request: Request,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
    date: Optional[date_cls] = Query(default=None),
    type: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
):
    # Проверяем наличие Cache-Control: no-cache
    
    # Формируем ключ кеша
   
   
    # Проверяем кеш

    if is_hit:
        # Возвращаем кешированный ответ с заголовком
        ...
        return response
    
    # Обрабатываем запрос
    user_tasks = await tasks.list(user["id"], date_eq=date, type_eq=type, q=q)
    if not user_tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No tasks found",
        )
    
    # Сохраняем в кеш (user_tasks уже список словарей)
    
    # Возвращаем ответ с заголовком

    return response
```


### 10. `src/app/api/importers.py`

**Что добавить:**

Импортеры (nager, weather, news) должны передавать `request_id` в HTTP-клиент. Нужно добавить `Request` в параметры и передать `request_id` через параметры `fetch_kwargs`.

**Проблема:** В текущей реализации `execute_import` вызывает `importer.fetch_raw(**fetch_kwargs)`, но импортеры используют `create_http_client()` внутри себя. Нужно модифицировать подход.

**Вариант 1:** Модифицировать импортеры для принятия `request_id`:

```python
# В WeatherImporter, NewsImporter, NagerImporter
async def fetch_raw(self, request_id: str = None, **kwargs) -> dict:
    # ...
    async with create_http_client(request_id=request_id) as client:
        # ... запрос к внешнему API
```

**Вариант 2:** Передавать `request_id` через `fetch_kwargs` в эндпоинтах:

```python
from fastapi import Request

@router.post("/weather", response_model=ImportResult)
async def import_weather(
    request: Request,
    request_body: WeatherImportRequest,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    request_id = request.state.request_id
    result = await execute_import(
        importer=WeatherImporter(),
        tasks_repo=tasks,
        user_id=user["id"],
        fetch_kwargs={**request_body.dict(), "request_id": request_id},
        normalize_kwargs=request_body.dict(),
    )
    return result
```

> **Примечание:** Текущая архитектура с `execute_import` затрудняет передачу `request_id`. Нужно выбрать один из подходов выше.

## Эндпоинты и примеры

### Запрос с X-Request-ID

**Запрос:**
```bash
curl -X GET "http://localhost:8000/tasks?type=task" \
  -H "Authorization: Bearer <token>" \
  -H "X-Request-ID: my-custom-id-123"
```

**Ответ:**
```
HTTP/1.1 200 OK
X-Request-ID: my-custom-id-123
X-Response-Time: 45
X-Cache-Hit: false
Content-Type: application/json

[
  {
    "id": "...",
    "title": "...",
    ...
  }
]
```

### Кеш-хит

**Первый запрос:**
```bash
curl -X GET "http://localhost:8000/tasks" \
  -H "Authorization: Bearer <token>"
```

**Ответ:**
```
HTTP/1.1 200 OK
X-Request-ID: 550e8400-e29b-41d4-a716-446655440000
X-Response-Time: 45
X-Cache-Hit: false
...
```

**Второй запрос (с теми же параметрами):**
```bash
curl -X GET "http://localhost:8000/tasks" \
  -H "Authorization: Bearer <token>"
```

**Ответ:**
```
HTTP/1.1 200 OK
X-Request-ID: 550e8400-e29b-41d4-a716-446655440000
X-Response-Time: 5
X-Cache-Hit: true
...
```

> Видно, что второй запрос (cache-hit) обработался в 9 раз быстрее (5ms vs 45ms).

### Обход кеша

**Запрос:**
```bash
curl -X GET "http://localhost:8000/tasks" \
  -H "Authorization: Bearer <token>" \
  -H "Cache-Control: no-cache"
```

**Ответ:**
```
HTTP/1.1 200 OK
X-Request-ID: ...
X-Response-Time: 45
X-Cache-Hit: false  # всегда false при no-cache
...
```

## План работ (чек-лист)

### Этап 1: Подготовка инфраструктуры
- [ ] 1.1. Добавить `redis` в `requirements.txt`
- [ ] 1.2. Расширить `src/app/core/config.py` параметрами Redis и кеша
- [ ] 1.3. Запустить Redis локально (Docker)

### Этап 2: Request Tracing Middleware
- [ ] 2.1. Создать `src/app/middleware/request_id.py` с `RequestTracingMiddleware`
- [ ] 2.2. Подключить middleware в `src/app/main.py`
- [ ] 2.3. Проверить генерацию/проброс `X-Request-ID`

### Этап 3: Redis-клиент
- [ ] 3.1. Создать `src/app/cache/redis.py` с классом `RedisCache`
- [ ] 3.2. Реализовать методы `connect()`, `disconnect()`, `get()`, `set()`
- [ ] 3.3. Реализовать `_make_key()` с хешированием параметров

### Этап 4: Кеш-сервис
- [ ] 4.1. Создать `src/app/cache/service.py` с функциями для работы с кешом
- [ ] 4.2. Интегрировать кеш с lifecycle приложения (startup/shutdown)

### Этап 5: Модификация HTTP-клиента
- [ ] 5.1. Обновить `src/app/core/http.py` для проброса `X-Request-ID`
- [ ] 5.2. Обновить все импортеры для передачи `request_id`

### Этап 6: Интеграция кеша в эндпоинты
- [ ] 6.1. Добавить кеширование для GET `/tasks`
- [ ] 6.2. Проверить добавление заголовков `X-Cache-Hit`

### Этап 7: Проверка и документация
- [ ] 7.1. Протестировать кеш-хит/мис с одинаковыми/разными параметрами
- [ ] 7.2. Проверить обход кеша при `Cache-Control: no-cache`
- [ ] 7.3. Проверить заголовки `X-Request-ID` и `X-Response-Time` в ответах
- [ ] 7.4. Обновить README с описанием кеша и middleware
- [ ] 7.5. Добавить переменные окружения в `.env.example`

## Архитектура и слои

```
project_root/
├── src/
│   └── app/
│       ├── main.py
│       ├── core/
│       │   ├── config.py            # Добавить Redis, CACHE_*
│       │   ├── security.py
│       │   ├── deps.py
│       │   └── http.py              # Добавить request_id в клиент
│       ├── middleware/              # НОВОЕ
│       │   ├── __init__.py
│       │   └── request_id.py        # RequestTracingMiddleware
│       ├── cache/                   # НОВОЕ
│       │   ├── __init__.py
│       │   ├── redis.py             # RedisCache
│       │   └── service.py           # get/set cached_response
│       ├── db/
│       │   ├── mongo.py
│       │   └── repositories.py
│       ├── models/
│       │   ├── users.py
│       │   └── tasks.py
│       ├── api/
│       │   ├── auth.py
│       │   ├── tasks.py             # Добавить кеширование
│       │   └── importers.py         # Передать request_id
│       ├── services/
│       │   ├── preview_service.py
│       │   └── nager.py
│       └── external/
│           ├── base.py
│           ├── nager.py
│           ├── weather_open_meteo.py
│           └── news_spaceflight.py
├── requirements.txt                 # Добавить redis
└── README.md                        # Обновить
```
