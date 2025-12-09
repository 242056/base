# API Студенческого Планировщика

Бэкенд-сервис для приложения студенческого планировщика, созданный с использованием FastAPI, MongoDB и Redis.

## Возможности

- **Управление задачами**: CRUD операции с задачами
- **Внешний импорт**: Праздники (Nager.Date), погода (OpenMeteo), новости (Spaceflight News)
- **Аутентификация**: JWT-токены
- **Кеширование**: Redis с событийной инвалидацией
- **Логирование**: Структурированное JSON-логирование
- **Dependency Injection**: Централизованное управление зависимостями
- **Фоновые задачи**: APScheduler для автоимпорта, очистки и напоминаний

## Архитектура

```
src/app/
├── core/
│   ├── config.py      # Конфигурация приложения
│   ├── deps.py        # Централизованные DI-зависимости
│   ├── logging.py     # Настройка логирования
│   └── security.py    # JWT и хеширование
├── api/
│   ├── auth.py        # Регистрация и логин
│   ├── tasks.py       # CRUD задач
│   └── importers.py   # Импорт из внешних API
├── services/
│   ├── scheduler.py   # Планировщик APScheduler
│   └── background_tasks.py  # Фоновые задачи
├── db/
│   ├── repositories.py # Абстракция над MongoDB
│   └── mongo.py       # Legacy совместимость
├── cache/
│   ├── redis.py       # Redis-клиент
│   └── service.py     # Сервис кеширования
├── external/
│   ├── nager.py       # Импорт праздников
│   ├── weather_open_meteo.py  # Импорт погоды
│   └── news_spaceflight.py    # Импорт новостей
└── main.py            # Точка входа FastAPI
```

## Конфигурация

### Основные переменные

| Переменная | По умолчанию | Описание |
|------------|--------------|----------|
| `MONGO_DSN` | `mongodb://localhost:27017` | MongoDB URI |
| `MONGO_DB` | `planner` | Имя базы данных |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis URI |
| `JWT_SECRET` | — | Секрет для JWT (обязательно сменить!) |

### Логирование и кеширование

| Переменная | По умолчанию | Описание |
|------------|--------------|----------|
| `LOG_LEVEL` | `INFO` | Уровень логирования |
| `LOG_FORMAT` | `json` | Формат (`json` или `text`) |
| `CACHE_ENABLED` | `true` | Включить кеш |
| `CACHE_TTL_TASKS_SECONDS` | `900` | TTL кеша задач |

### Фоновые задачи (Scheduler)

| Переменная | По умолчанию | Описание |
|------------|--------------|----------|
| `SCHEDULER_ENABLED` | `true` | Включить планировщик |
| `AUTO_IMPORT_ENABLED` | `false` | Автоматический импорт |
| `AUTO_IMPORT_INTERVAL_MINUTES` | `60` | Интервал автоимпорта |
| `CLEANUP_ENABLED` | `true` | Автоматическая очистка |
| `CLEANUP_INTERVAL_HOURS` | `24` | Интервал очистки |
| `CLEANUP_EXPIRED_DAYS` | `90` | Удалять задачи старше N дней |
| `REMINDERS_ENABLED` | `true` | Напоминания |
| `REMINDER_CHECK_INTERVAL_MINUTES` | `15` | Интервал проверки |
| `REMINDER_BEFORE_MINUTES` | `30` | Напоминать за N минут |

### Пулы соединений

| Переменная | По умолчанию | Описание |
|------------|--------------|----------|
| `MONGO_POOL_SIZE` | `10` | Размер пула MongoDB |
| `REDIS_POOL_SIZE` | `10` | Размер пула Redis |

## Запуск

1. **Установите зависимости**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Запустите MongoDB и Redis**:
   ```bash
   # Docker
   docker run -d -p 27017:27017 mongo
   docker run -d -p 6379:6379 redis
   ```

3. **Настройте переменные окружения**:
   ```bash
   cp .env.example .env
   # Отредактируйте .env
   ```

4. **Запустите сервер**:
   ```bash
   uvicorn src.app.main:app --reload
   ```

5. **Доступ к API**:
   - Swagger UI: http://localhost:8000/docs
   - ReDoc: http://localhost:8000/redoc

## Dependency Injection

Все зависимости централизованы в `src/app/core/deps.py`:

```python
from src.app.core.deps import (
    get_tasks_repo,       # Репозиторий задач
    get_users_repo,       # Репозиторий пользователей
    get_cache_service,    # Сервис кеша
    get_nager_importer,   # Импортер праздников
    get_weather_importer, # Импортер погоды
    get_news_importer,    # Импортер новостей
    get_current_user,     # Текущий пользователь
)
```

## Фоновые задачи

Планировщик запускается автоматически при старте приложения:

- **auto_import_task**: Импорт данных из внешних API
- **cleanup_expired_tasks**: Удаление устаревших задач
- **check_reminders**: Проверка напоминаний

Логи фоновых задач:
```json
{"time":"...","level":"INFO","message":"Cleanup completed: removed 42 expired tasks","logger":"scheduler"}
```

## API Эндпоинты

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/auth/register` | Регистрация |
| POST | `/auth/jwt/login` | Логин |
| GET | `/tasks` | Список задач |
| POST | `/tasks` | Создать задачу |
| GET | `/tasks/{id}` | Получить задачу |
| PATCH | `/tasks/{id}` | Обновить задачу |
| DELETE | `/tasks/{id}` | Удалить задачу |
| POST | `/import/nager` | Импорт праздников |
| POST | `/import/weather` | Импорт погоды |
| POST | `/import/news` | Импорт новостей |

## Версия

**0.3.0** — Dependency Injection, фоновые задачи, рефакторинг архитектуры
