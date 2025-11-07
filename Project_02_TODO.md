# Часть 2 — Backend-сервис на FastAPI с MongoDB и авторизацией

## Цель проекта

Разработать полнофункциональный REST API сервис для управления задачами с:
- Многопользовательской системой авторизации (JWT)
- Хранением данных в MongoDB
- Интеграцией с внешним API (Nager.Date) для импорта праздников

## Основные задачи проекта

1. **Настроить FastAPI-приложение** с конфигурацией и подключением к MongoDB.
2. **Реализовать авторизацию**:
   - Регистрация пользователей с хешированием паролей
   - Аутентификация с выдачей JWT-токенов
   - Защита эндпоинтов (Bearer authentication)
3. **Создать CRUD-операции** для задач/событий, привязанных к конкретному пользователю.
4. **Ограничить доступ** к CRUD и импорт-маршрутам только авторизованным пользователям.
5. **Разработать модуль импорта** праздников из Nager.Date с нормализацией и дедупликацией данных.
6. **Обеспечить документацию** (Swagger).

## Исходные данные и источники

- **Публичные API**
    - [https://date.nager.at](https://date.nager.at) — JSON.  

- **Переменные окружения (.env)**
    - `MONGODB_DSN` — строка подключения к MongoDB.
    - `JWT_SECRET` — секретный ключ для подписания токенов.
    - `JWT_EXPIRE_MINUTES` — время жизни токена.
- **Документация**
    - [FastAPI](https://fastapi.tiangolo.com).
    - [Motor (async MongoDB driver)](https://motor.readthedocs.io).
    - [Python-jose](https://python-jose.readthedocs.io).

## Входные данные

- HTTP-запросы:
    - Регистрация: `email`, `password`.
    - Логин: `email`, `password`.
    - CRUD: JSON-тела задач/событий + query-фильтры.
    - Импорт Nager: `country` (ISO-2), `year`.
- Переменные окружения:
    - `MONGO_DSN` (например, `mongodb://localhost:27017`).
    - `MONGO_DB` (например, `planner`).
    - `JWT_SECRET` (≥ 32 символов).
    - `JWT_EXPIRE_MINUTES` (например, `60`).

## Требования (ТЗ)

### Функциональные

- Асинхронные маршруты FastAPI.
- **Авторизация**:
    - `POST /auth/register` — создать пользователя (email + пароль), ответ 201.
    - `POST /auth/jwt/login` — выдать `access_token` (JWT, Bearer), form-data.
    - Доступ к CRUD/импорту — **только** с валидным токеном (`Authorization: Bearer <token>`).
    - Многопользовательский режим — каждый пользователь видит **только свои** задачи.
- CRUD по задачам/событиям (в пределах текущего пользователя):
    - `POST /tasks`;
    - `GET /tasks` (фильтры: `date`, `type`, `q`);
    - `GET /tasks/{id}`;
    - `PATCH /tasks/{id}`;
    - `DELETE /tasks/{id}`.
- Импорт из Nager.Date:
    - `POST /import/nager?country=XX&year=YYYY` — сохранить `type="holiday"` с дедупликацией.
- Хранилище: **MongoDB (Motor)**.
- Документация: Swagger `/docs`, OpenAPI `/openapi.json`.
- (Опционально) HTML-просмотр `/ui/tasks` (Jinja2).

### Нефункциональные

- Python 3.12+, **async**-вызовы БД.
- Стиль кода (**ruff / PEP 8**).
- Пароли — **хеш** (`passlib[bcrypt]`); JWT — секрет из ENV, TTL (например, 60 мин.).
- Валидация входа (Pydantic), корректные HTTP-статусы, JSON-сообщения об ошибках.

## Эндпоинты и примеры

### Регистрация

`POST /auth/register`:

```json
{
  "email": "alice@example.com",
  "password": "Qwerty123!"
}
```

**201 Created**:

```json
{
  "id": "66cf1db2e9...",
  "email": "alice@example.com"
}
```

Ошибки: `409 {"detail":"Email already registered"}`.

### Логин

`POST /auth/jwt/login`:

**Важно:** Используется `application/x-www-form-urlencoded`, а не JSON!

**Формат запроса (form-data):**
```
username=alice@example.com&password=Qwerty123!
```

**Пример curl:**
```bash
curl -X POST http://localhost:8000/auth/jwt/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=alice@example.com&password=Qwerty123!"
```

**200 OK**:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

Ошибки: `401 {"detail":"Invalid credentials"}` или `{"detail":"LOGIN_BAD_CREDENTIALS"}`.

### Создать задачу

`POST /tasks` (Bearer):

```json
{
  "title": "Сдать ДЗ по FastAPI",
  "date": "2025-10-02",
  "type": "task"
}
```

**201 Created** — объект `TaskOut`.

### Список задач

`GET /tasks?date=2025-10-02&type=task&q=FastAPI` (Bearer) → **200 OK** — `[TaskOut]`.

### Получить/обновить/удалить

- `GET /tasks/{id}` — **200/404**.
- `PATCH /tasks/{id}` — **200**.
- `DELETE /tasks/{id}` — **204/404**.

### Импорт Nager.Date

`POST /import/nager?country=RO&year=2025` (Bearer).

**200 OK**:

```json
{
  "imported": 12,
  "skipped": 3,
  "details": [
    {
      "id": "...",
      "title": "National Day",
      "date": "2025-12-01",
      "type": "holiday"
    }
  ]
}
```

Ошибки: `400` (валидация), `502` (внешний сервис недоступен).

## План работ (чек-лист)

### Этап 1: Настройка проекта и конфигурация
- [ ] 1.1. Изучить структуру проекта (см. раздел "Структура проекта")
- [ ] 1.2. Настроить конфигурацию (`config.py`) с переменными окружения
- [ ] 1.3. Инициализировать FastAPI приложение (`main.py`)
- [ ] 1.4. Подключить MongoDB (Motor)

### Этап 2: Модели данных 
- [ ] 2.1. Изучить модель `User` для MongoDB (email, hashed_password)
- [ ] 2.2. Изучить модель `Task` для MongoDB (user_id, title, date, type, status, source, meta)
- [ ] 2.3. Изучить Pydantic схемы для валидации (`UserCreate`, `TaskCreate`, `TaskUpdate`, `TaskOut`)
- [ ] 2.4. (Опционально) Настроить индексы в MongoDB (unique на email, композитные на tasks)

### Этап 3: Авторизация
**Обязательно изучи спецификацию авторизации, чтобы точно понять, как она должна работать в проекте в AUTH_SPECIFICATION.md**

- [ ] 3.1. Выбрать подход: ручная JWT или FastAPI Users
- [ ] 3.2. Настроить хеширование паролей (`passlib[bcrypt]`)
- [ ] 3.3. Реализовать генерацию и валидацию JWT токенов
- [ ] 3.4. Создать эндпоинт `POST /auth/register` (201, JSON)
- [ ] 3.5. Создать эндпоинт `POST /auth/jwt/login` (200, form-data → JWT)
- [ ] 3.6. Создать зависимость `get_current_user` для извлечения пользователя из токена
- [ ] 3.7. Протестировать регистрацию и логин вручную или через Swagger

### Этап 4: CRUD операции для задач
- [ ] 4.1. `POST /tasks` — создание задачи (требует авторизации)
- [ ] 4.2. `GET /tasks` — список задач с фильтрами (только свои задачи!)
- [ ] 4.3. `GET /tasks/{id}` — получение задачи (проверка владельца)
- [ ] 4.4. `PATCH /tasks/{id}` — обновление задачи (проверка владельца)
- [ ] 4.5. `DELETE /tasks/{id}` — удаление задачи (проверка владельца)
- [ ] 4.6. Убедиться, что все эндпоинты возвращают **только** задачи текущего пользователя

### Этап 5: Импорт из Nager.Date
- [ ] 5.1. Создать HTTP-клиент для Nager.Date API
- [ ] 5.2. Реализовать функцию `fetch_nager_public_holidays(country, year)`
- [ ] 5.2. Создать эндпоинт `POST /import/nager?country=XX&year=YYYY`
- [ ] 5.3. Реализовать дедупликацию по `(user_id, meta.source_id)`
- [ ] 5.4. Обработать ошибки внешнего сервиса

### Этап 6: Документация
- [ ] 6.1. Обновить README.md с инструкциями по запуску
- [ ] 6.2. Проверить Swagger документацию на `/docs`
- [ ] 6.3. (Опционально) Добавить HTML интерфейс `/ui/tasks`

- **`README.md`:** подготовь краткое описание, системные требования, команды локального запуска и ссылку на Swagger‑документацию (`/docs`).

> Должно быть достаточно трёх команд, чтобы поднять проект локально: создание виртуального окружения, установка зависимостей, запуск приложения.

## Рекомендации по Git

- Ветка: `part-2-fastapi-mongo-auth`.
- MR в `main`:
    - со списком эндпоинтов;
    - инструкцией запуска;
    - ссылкой на Swagger.