# Часть 3 — Асинхронные интеграции: погода и космические новости

## Цель проекта

Расширить backend-сервис из **Проекта 2** новыми асинхронными эндпоинтами импорта для работы с внешними API:
- Интеграция с **Open-Meteo** (прогноз погоды) - генерация задач-напоминаний
- Интеграция с **Spaceflight News API** - импорт новостей о космонавтике
- Унификация всех импортеров под единый интерфейс
- Обеспечение дедупликации и обработки частичных ошибок

## Основные задачи проекта

1. **Создать унифицированную архитектуру импортеров** с общим протоколом и сервисным слоем
2. **Реализовать HTTP-клиент** с таймаутами и переиспользуемой сессией через `httpx.AsyncClient`
3. **Разработать два новых импортера**:
   - Weather (Open-Meteo) — генерация задач по погодным условиям
   - News (Spaceflight News API) — импорт космических новостей
4. **Провести рефакторинг существующего Nager-импортера** под новую архитектуру
5. **Расширить модель данных** поддержкой новых типов источников
6. **Обеспечить дедупликацию** по `user_id + meta.source_id`

## Исходные данные и источники

### Публичные API

1. **Open-Meteo Forecast API**  
   - URL: `https://api.open-meteo.com/v1/forecast`
   - Параметры: `latitude`, `longitude`, `daily` (weathercode, temperature_2m_max, temperature_2m_min)
   - Документация: [https://open-meteo.com/en/docs](https://open-meteo.com/en/docs)

2. **Spaceflight News API v4**  
   - URL: `https://api.spaceflightnewsapi.net/v4/articles`
   - Параметры: `search` (q), `published_at_gte` (from), `limit`
   - Документация: [https://api.spaceflightnewsapi.net/v4/docs/](https://api.spaceflightnewsapi.net/v4/docs/)

3. **Nager.Date API** (из Части 2)  
   - URL: `https://date.nager.at/api/v3/PublicHolidays/{year}/{country}`

### Переменные окружения

К существующим из Части 2 добавляются (опционально):
- `HTTP_TIMEOUT` — таймаут для внешних запросов (по умолчанию 10 секунд)
- `HTTP_MAX_CONNECTIONS` — лимит соединений (по умолчанию 10)

## Входные данные

### POST /import/weather

**Body (JSON):**
```json
{
  "lat": 44.43,
  "lon": 26.10,
  "days": 3,
  "hot_from": 25,
  "cold_to": 0
}
```

**Параметры:**
- `lat` (float, обязательный) — широта (-90 до 90)
- `lon` (float, обязательный) — долгота (-180 до 180)
- `days` (int, опциональный) — количество дней прогноза (1–7, по умолчанию 3)
- `hot_from` (float, опциональный) — порог жары в °C (по умолчанию 25)
- `cold_to` (float, опциональный) — порог холода в °C (по умолчанию 0)

### POST /import/news

**Body (JSON):**
```json
{
  "q": "spacex",
  "from": "2025-10-01",
  "limit": 10
}
```

**Параметры:**
- `q` (str, обязательный) — поисковый запрос (минимум 1 символ)
- `from` (date, опциональный) — нижняя граница даты публикации (ISO 8601)
- `limit` (int, опциональный) — максимум результатов (1–50, по умолчанию 20)

### POST /import/nager

Параметры остаются как в Части 2 (query parameters):
- `country` (str) — ISO-2 код страны
- `year` (int) — год (1900–2100)

## Требования (ТЗ)

### Функциональные

#### Архитектура импортеров
- Создать базовый протокол `ExternalImporter` в `src/app/external/base.py`
- Разделить ответственность:
  - `external/*` — только сетевые вызовы и первичный парсинг ответа
  - `services/import_service.py` — оркестрация (fetch -> normalize -> save -> format response)
- Все импортеры должны реализовывать единый интерфейс

#### Эндпоинты (требуют Bearer-авторизации)
- `POST /import/weather` — импорт погодных задач
- `POST /import/news` — импорт космических новостей  
- `POST /import/nager` — рефакторинг под новую архитектуру

#### Формат ответа (унифицированный)
```json
{
  "imported": 3,
  "skipped": 1,
  "details": [
    {
      "id": "66d0aa22e9...",
      "title": "Взять зонт",
      "date": "2025-10-11",
      "type": "task",
      "status": "todo",
      "source": "open-meteo"
    }
  ],
  "errors": []
}
```

#### Дедупликация
- Ключ уникальности: `(user_id, meta.source_id)`
- При попытке создать дубликат — пропустить (не ошибка)
- Счетчик `skipped` увеличивается на количество пропущенных

#### Частичный успех
- Если часть записей импортировалась, а часть нет — вернуть **200 OK**
- Успешные записи попадают в `details[]`
- Ошибочные — в `errors[]` с описанием проблемы
- Если **все** записи провалились — вернуть **502 Bad Gateway**

### Нефункциональные

- **Асинхронность**: все вызовы БД и внешних API — `async/await`
- **HTTP-клиент**: `httpx.AsyncClient` с настройками:
  - `timeout` — 10 секунд
  - `limits` — `httpx.Limits(max_connections=10, max_keepalive_connections=5)`
  - Переиспользование через контекстный менеджер или фабрику
- **Обработка ошибок**:
  - `httpx.TimeoutException` - 502 Bad Gateway
  - `httpx.HTTPStatusError` (5xx от API) - 502 Bad Gateway
  - `httpx.HTTPStatusError` (4xx от API) - 400 Bad Request
  - Некорректные входные данные - 422 Unprocessable Entity
- **Валидация**: Pydantic-схемы для всех запросов
- **Код-стайл**: ruff (PEP 8)

## Нормализация данных

### Weather (Open-Meteo -> задачи)

**Вход (API ответ):**
```json
{
  "daily": {
    "time": ["2025-10-11", "2025-10-12", "2025-10-13"],
    "weathercode": [61, 0, 80],
    "temperature_2m_max": [18.5, 28.3, 15.2],
    "temperature_2m_min": [8.1, 12.4, -2.0]
  }
}
```

**Правила генерации задач:**

Для каждого дня проверяются условия (может быть несколько задач на один день):

1. **Осадки** (`weathercode` ∈ {51–67, 80–82}):
   - `title`: `"Взять зонт"`
   - `meta.source_id`: `"openmeteo_{lat}_{lon}_{date}_rain"`

2. **Жара** (`temperature_2m_max >= hot_from`):
   - `title`: `"Пить больше воды"`
   - `meta.source_id`: `"openmeteo_{lat}_{lon}_{date}_hot"`

3. **Холод** (`temperature_2m_min <= cold_to`):
   - `title`: `"Тёплая одежда"`
   - `meta.source_id`: `"openmeteo_{lat}_{lon}_{date}_cold"`

**Выход (документ для MongoDB):**
```python
{
    "title": "Взять зонт",
    "date": "2025-10-11",  # ISO строка
    "type": "task",
    "status": "todo",
    "source": "open-meteo",
    "meta": {
        "source_id": "openmeteo_44.43_26.10_2025-10-11_rain"
    }
}
```

### News (Spaceflight News API -> новости)

**Вход (API ответ):**
```json
{
  "results": [
    {
      "id": 12345,
      "title": "SpaceX launches new satellite",
      "url": "https://example.com/article",
      "published_at": "2025-10-10T14:30:00Z"
    }
  ]
}
```

**Правила:**
- `title` — берется как есть из поля `title`
- `date` — первые 10 символов из `published_at` (`YYYY-MM-DD`)
- `type` — `"news"`
- `source` — `"spaceflight"`
- `meta.source_url` — поле `url` из ответа
- `meta.source_id` — `"spaceflight_{id}"` (если `id` есть) или `"spaceflight_{hash(url)}"`

**Выход (документ для MongoDB):**
```python
{
    "title": "SpaceX launches new satellite",
    "date": "2025-10-10",
    "type": "news",
    "status": "todo",
    "source": "spaceflight",
    "meta": {
        "source_id": "spaceflight_12345",
        "source_url": "https://example.com/article"
    }
}
```

### Nager (праздники — без изменений)

Логика остается из Части 2, но:
- Перенести в `src/app/external/nager.py`
- Адаптировать под протокол `ExternalImporter`
- Использовать общий сервис импорта

## Эндпоинты и примеры

### Импорт погоды

**Запрос:**
```bash
curl -X POST http://localhost:8000/import/weather \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "lat": 44.43,
    "lon": 26.10,
    "days": 3,
    "hot_from": 27
  }'
```

**Ответ (200 OK):**
```json
{
  "imported": 2,
  "skipped": 1,
  "details": [
    {
      "id": "66d0aa22e9...",
      "title": "Взять зонт",
      "date": "2025-10-11",
      "type": "task",
      "status": "todo",
      "source": "open-meteo"
    },
    {
      "id": "66d0aa55f0...",
      "title": "Пить больше воды",
      "date": "2025-10-12",
      "type": "task",
      "status": "todo",
      "source": "open-meteo"
    }
  ],
  "errors": []
}
```

**Ошибки:**
- `400` — некорректные координаты (`lat` не в [-90, 90], `lon` не в [-180, 180])
- `400` — некорректный `days` (не в [1, 7])
- `401` — нет/просрочен токен
- `422` — ошибка валидации схемы
- `502` — таймаут или ошибка Open-Meteo API

### Импорт новостей

**Запрос:**
```bash
curl -X POST http://localhost:8000/import/news \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "q": "spacex",
    "from": "2025-10-01",
    "limit": 10
  }'
```

**Ответ (200 OK):**
```json
{
  "imported": 3,
  "skipped": 0,
  "details": [
    {
      "id": "66d0bb33f1...",
      "title": "SpaceX launches new satellite",
      "date": "2025-10-10",
      "type": "news",
      "status": "todo",
      "source": "spaceflight"
    }
  ],
  "errors": []
}
```

**Ошибки:**
- `400` — пустой `q` или неверный формат даты `from`
- `400` — `limit` не в диапазоне [1, 50]
- `401` — нет/просрочен токен
- `422` — ошибка валидации схемы
- `502` — таймаут или ошибка Spaceflight API

### Рефакторинг Nager

Эндпоинт остается: `POST /import/nager?country=RO&year=2025`

Формат ответа унифицируется:
```json
{
  "imported": 12,
  "skipped": 3,
  "details": [ /* TaskOut объекты */ ],
  "errors": []
}
```

## Детализация файлов

### 1. `src/app/core/config.py`

**Что изменить:**

Добавить в класс `Settings`:
```python
HTTP_TIMEOUT: int = field(default_factory=lambda: int(get_env("HTTP_TIMEOUT", default="10", required=False)))
HTTP_MAX_CONNECTIONS: int = field(default_factory=lambda: int(get_env("HTTP_MAX_CONNECTIONS", default="10", required=False)))
```

### 2. `src/app/core/http.py` 
**Назначение:** фабрика для создания настроенного `httpx.AsyncClient`

**Примерная структура:**
```python
import httpx
from src.app.core.config import settings

def create_http_client() -> httpx.AsyncClient:
    """
    Создает настроенный HTTP-клиент с таймаутами и лимитами.
    """
    return httpx.AsyncClient(
        timeout=settings.HTTP_TIMEOUT,
        limits=httpx.Limits(
            max_connections=settings.HTTP_MAX_CONNECTIONS,
            max_keepalive_connections=5
        ),
        headers={"Accept": "application/json"}
    )
```

**Использование:**
```python
async with create_http_client() as client:
    response = await client.get(url)
```

### 3. `src/app/models/tasks.py`

**Что изменить:**

1. Расширить `AllowedType`:
```python
AllowedType = Literal["task", "meeting", "deadline", "holiday", "news"]
```

2. Расширить `source` в `TaskOut`:
```python
source: Literal["local", "nager", "open-meteo", "spaceflight"] = "local"
```

3. Добавить схему ответа импортера:
```python
class ImportTaskOut(BaseModel):
    id: str
    title: str
    date: date
    type: AllowedType
    status: AllowedStatus
    source: str

class ImportResult(BaseModel):
    imported: int
    skipped: int
    details: list[ImportTaskOut]
    errors: list[str] = []
```

4. Добавить схемы запросов:
```python
class WeatherImportRequest(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    days: int = Field(default=3, ge=1, le=7)
    hot_from: float = 25.0
    cold_to: float = 0.0

class NewsImportRequest(BaseModel):
    q: constr(min_length=1)
    from_: Optional[date] = Field(default=None, alias="from")
    limit: int = Field(default=20, ge=1, le=50)
```

### 4. `src/app/external/base.py`

**Назначение:** протокол (интерфейс) для всех импортеров

**Содержимое:**
```python
from typing import Protocol, Any

class ExternalImporter(Protocol):
    """
    Протокол для всех внешних импортеров.
    """
    
    async def fetch_raw(self, **kwargs) -> dict | list:
        """
        Выполняет HTTP-запрос к внешнему API и возвращает сырые данные.
        
        Raises:
            httpx.HTTPStatusError: при ошибках HTTP
            httpx.TimeoutException: при таймауте
        """
        ...
    
    def normalize(self, raw: dict | list, **kwargs) -> list[dict[str, Any]]:
        """
        Нормализует сырые данные API к формату TaskDict.
        
        Returns:
            Список словарей с полями: title, date, type, status, source, meta
        """
        ...
```

### 5. `src/app/external/nager.py`

**Назначение:** рефакторинг существующей логики из `services/nager.py`

**Что перенести:**
- Функцию `fetch_nager_public_holidays` -> в метод `fetch_raw`
- Функцию `normalize_nager_item` -> в метод `normalize`
- Вспомогательные функции (`slugify`)

**Примерная структура:**
```python
import httpx
from typing import Any

NAGER_BASE_URL = "https://date.nager.at/api/v3/PublicHolidays"

class NagerImporter:
    """Импортер праздников из Nager.Date API."""
    
    async def fetch_raw(self, country: str, year: int) -> list[dict]:
        """
        Получает список праздников для страны и года.
        """
        url = f"{NAGER_BASE_URL}/{year}/{country.upper()}"
        # ... логика запроса через httpx
        ...
    
    def normalize(self, raw: list[dict], country: str, **kwargs) -> list[dict[str, Any]]:
        """
        Нормализует праздники к формату TaskDict.
        """
        # ... логика нормализации
        ...
```

### 6. `src/app/external/weather_open_meteo.py`

**Назначение:** импортер погоды из Open-Meteo

**API endpoint:** `https://api.open-meteo.com/v1/forecast`

**Параметры запроса:**
- `latitude`, `longitude`
- `daily=weathercode,temperature_2m_max,temperature_2m_min`
- `forecast_days={days}`
- `timezone=auto`

**Коды осадков:**
- 51–55: drizzle
- 56–57: freezing drizzle
- 61–65: rain
- 66–67: freezing rain
- 80–82: rain showers

**Примерная структура:**
```python
import httpx
from typing import Any

OPENMETEO_URL = "https://api.open-meteo.com/v1/forecast"
RAIN_CODES = {51, 52, 53, 54, 55, 56, 57, 61, 62, 63, 64, 65, 66, 67, 80, 81, 82}

class WeatherImporter:
    """Импортер погодных задач из Open-Meteo API."""
    
    async def fetch_raw(self, lat: float, lon: float, days: int = 3) -> dict:
        """
        Получает прогноз погоды на указанное количество дней.
        """
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "weathercode,temperature_2m_max,temperature_2m_min",
            "forecast_days": days,
            "timezone": "auto"
        }
        # ... запрос через httpx
        ...
    
    def normalize(
        self, 
        raw: dict, 
        lat: float, 
        lon: float, 
        hot_from: float = 25.0, 
        cold_to: float = 0.0,
        **kwargs
    ) -> list[dict[str, Any]]:
        """
        Генерирует задачи по погодным условиям.
        
        Для каждого дня проверяет:
        - weathercode в RAIN_CODES → "Взять зонт"
        - temperature_2m_max >= hot_from → "Пить больше воды"
        - temperature_2m_min <= cold_to → "Тёплая одежда"
        """
        tasks = []
        daily = raw.get("daily", {})
        dates = daily.get("time", [])
        codes = daily.get("weathercode", [])
        temps_max = daily.get("temperature_2m_max", [])
        temps_min = daily.get("temperature_2m_min", [])
        
        for i, date_str in enumerate(dates):
            # Проверка осадков
            if codes[i] in RAIN_CODES:
                tasks.append({
                    "title": "Взять зонт",
                    "date": date_str,
                    "type": "task",
                    "status": "todo",
                    "source": "open-meteo",
                    "meta": {
                        "source_id": f"openmeteo_{lat}_{lon}_{date_str}_rain"
                    }
                })
            
            # ... аналогично для жары и холода
        
        return tasks
```

### 7. `src/app/external/news_spaceflight.py`

**Назначение:** импортер новостей из Spaceflight News API

**API endpoint:** `https://api.spaceflightnewsapi.net/v4/articles`

**Параметры запроса:**
- `search` — поисковый запрос
- `published_at_gte` — фильтр по дате (ISO формат)
- `limit` — максимум результатов

**Примерная структура:**
```python
import httpx
from typing import Any, Optional
from datetime import date
import hashlib

SPACEFLIGHT_URL = "https://api.spaceflightnewsapi.net/v4/articles"

class NewsImporter:
    """Импортер новостей из Spaceflight News API."""
    
    async def fetch_raw(
        self, 
        q: str, 
        from_date: Optional[date] = None, 
        limit: int = 20
    ) -> dict:
        """
        Получает новости по запросу.
        """
        params = {
            "search": q,
            "limit": limit
        }
        if from_date:
            params["published_at_gte"] = from_date.isoformat()
        
        # ... запрос через httpx
        ...
    
    def normalize(self, raw: dict, **kwargs) -> list[dict[str, Any]]:
        """
        Нормализует новости к формату TaskDict.
        """
        tasks = []
        for article in raw.get("results", []):
            article_id = article.get("id")
            url = article.get("url", "")
            
            # Генерация source_id
            if article_id:
                source_id = f"spaceflight_{article_id}"
            else:
                # Хеш URL, если id нет
                url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
                source_id = f"spaceflight_{url_hash}"
            
            tasks.append({
                "title": article.get("title", "Untitled"),
                "date": article.get("published_at", "")[:10],  # YYYY-MM-DD
                "type": "news",
                "status": "todo",
                "source": "spaceflight",
                "meta": {
                    "source_id": source_id,
                    "source_url": url
                }
            })
        
        return tasks
```

### 8. `src/app/services/import_service.py`

**Назначение:** унифицированная оркестрация импорта

**Примерная структура:**
```python
from typing import Any
from src.app.external.base import ExternalImporter
from src.app.db.repositories import TasksRepository
from src.app.models.tasks import ImportResult, ImportTaskOut

async def execute_import(
    importer: ExternalImporter,
    user_id: str,
    tasks_repo: TasksRepository,
    fetch_kwargs: dict[str, Any],
    normalize_kwargs: dict[str, Any] = None
) -> ImportResult:
    """
    Универсальная функция импорта:
    1. Вызывает importer.fetch_raw(**fetch_kwargs)
    2. Вызывает importer.normalize(raw, **normalize_kwargs)
    3. Сохраняет через tasks_repo.insert_many_generic()
    4. Формирует ImportResult
    
    Raises:
        httpx.HTTPStatusError: при ошибках внешнего API
        httpx.TimeoutException: при таймауте
    """
    normalize_kwargs = normalize_kwargs or {}
    
    # Fetch
    raw_data = await importer.fetch_raw(**fetch_kwargs)
    
    # Normalize
    normalized = importer.normalize(raw_data, **normalize_kwargs)
    
    # Save
    inserted_count, inserted_docs = await tasks_repo.insert_many_generic(
        user_id=user_id,
        items=normalized
    )
    
    # Format result
    details = [
        ImportTaskOut(
            id=doc["id"],
            title=doc["title"],
            date=doc["date"],
            type=doc["type"],
            status=doc["status"],
            source=doc["source"]
        )
        for doc in inserted_docs
    ]
    
    return ImportResult(
        imported=inserted_count,
        skipped=len(normalized) - inserted_count,
        details=details,
        errors=[]
    )
```

### 9. `src/app/db/repositories.py`

**Что добавить:**

Метод для универсальной дедупликации (обобщение `insert_many_nager`):

```python
async def insert_many_generic(
    self, 
    user_id: str, 
    items: list[TaskDict]
) -> tuple[int, list[TaskDict]]:
    """
    Универсальный метод вставки с дедупликацией по meta.source_id.
    
    Логика аналогична insert_many_nager, но работает для любых источников.
    """
    # ... реализация аналогична insert_many_nager
    ...
```

**Для `TasksRepository` Protocol:** добавить сигнатуру метода.

**Для `MotorTasksRepository`:** реализовать логику (можно просто переименовать `insert_many_nager`).

**Для `InMemoryTasksRepository`:** реализовать для тестов.

### 10. `src/app/api/importers.py`

**Что изменить:**

1. **Рефакторить `/nager`:**

```python
from src.app.external.nager import NagerImporter
from src.app.services.import_service import execute_import
from src.app.models.tasks import ImportResult

@router.post("/nager", response_model=ImportResult)
async def import_nager(
    country: Annotated[str, Query(min_length=2, max_length=2)],
    year: Annotated[int, Query(ge=1900, le=2100)],
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    """Импорт праздников из Nager.Date API."""
    ...
```

2. **Добавить `/weather`:**

```python
from src.app.external.weather_open_meteo import WeatherImporter
from src.app.models.tasks import WeatherImportRequest

@router.post("/weather", response_model=ImportResult)
async def import_weather(
    request: WeatherImportRequest,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    """Импорт погодных задач из Open-Meteo API."""
    ...
```

3. **Добавить `/news`:**

```python
from src.app.external.news_spaceflight import NewsImporter
from src.app.models.tasks import NewsImportRequest

@router.post("/news", response_model=ImportResult)
async def import_news(
    request: NewsImportRequest,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    """Импорт новостей из Spaceflight News API."""
    ...
```

## План работ (чек-лист)

### Этап 1: Подготовка инфраструктуры
- [ ] 1.1. Создать `src/app/core/http.py` с фабрикой `create_http_client()`
- [ ] 1.2. Расширить `src/app/core/config.py` параметрами HTTP-клиента
- [ ] 1.3. Обновить `requirements.txt` (добавить `httpx`)

### Этап 2: Расширение моделей данных
- [ ] 2.1. Расширить `AllowedType` в `models/tasks.py` (добавить `"news"`)
- [ ] 2.2. Расширить `source` в `TaskOut` (добавить `"open-meteo"`, `"spaceflight"`)
- [ ] 2.3. Создать `ImportResult`, `ImportTaskOut` в `models/tasks.py`
- [ ] 2.4. Создать `WeatherImportRequest` и `NewsImportRequest` в `models/tasks.py`

### Этап 3: Архитектура импортеров
- [ ] 3.1. Создать `src/app/external/__init__.py`
- [ ] 3.2. Создать `src/app/external/base.py` с протоколом `ExternalImporter`
- [ ] 3.3. Создать `src/app/services/import_service.py` с функцией `execute_import()`

### Этап 4: Реализация импортеров
- [ ] 4.1. Рефакторить `services/nager.py` → `external/nager.py` (класс `NagerImporter`)
- [ ] 4.2. Создать `external/weather_open_meteo.py` (класс `WeatherImporter`)
- [ ] 4.3. Создать `external/news_spaceflight.py` (класс `NewsImporter`)

### Этап 5: Расширение репозиториев
- [ ] 5.1. Добавить метод `insert_many_generic()` в `TasksRepository` Protocol
- [ ] 5.2. Реализовать `insert_many_generic()` в `MotorTasksRepository`
- [ ] 5.3. Реализовать `insert_many_generic()` в `InMemoryTasksRepository` (для тестов)

### Этап 6: Эндпоинты
- [ ] 6.1. Рефакторить `POST /import/nager` в `api/importers.py`
- [ ] 6.2. Создать `POST /import/weather` в `api/importers.py`
- [ ] 6.3. Создать `POST /import/news` в `api/importers.py`
- [ ] 6.4. Убедиться, что все эндпоинты требуют Bearer-авторизации

### Этап 7: Документация
- [ ] 7.1. Обновить README.md с описанием новых эндпоинтов
- [ ] 7.2. Добавить примеры вызова `/import/weather` и `/import/news`
- [ ] 7.3. Проверить Swagger (`/docs`) на корректность новых эндпоинтов



