
## Описание
API для управления задачами, интеграции с внешними сервисами и планирования.

## Установка и запуск

### 1. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 2. Настройка переменных окружения
Создайте файл `.env` в корневой директории проекта и добавьте следующие переменные:

```
MONGO_DSN= mongodb://localhost:27017
MONGO_DB= 
JWT_SECRET= 
JWT_ALG=HS256
JWT_EXPIRE_MINUTES=60

```

### 3. Запуск приложения
Сначала поднимите базу данных (ниже один из возможных вариантов):
```bash
docker run -d -p 27017:27017 --name planner mongo:latest    
```
Затем запустите приложение
```bash
uvicorn src.app.main:app --reload
```

Приложение будет доступно по адресу: [http://127.0.0.1:8000](http://127.0.0.1:8000)

## Эндпоинты

### Аутентификация
- **POST /auth/register** — Регистрация нового пользователя.
- **POST /auth/login** — Авторизация пользователя.

### Управление задачами
- **GET /tasks** — Получение списка задач.
- **POST /tasks** — Создание новой задачи.
- **PATCH /tasks/{task_id}** — Обновление задачи.
- **DELETE /tasks/{task_id}** — Удаление задачи.

### Импорт праздников
- **POST /import/nager** — Импорт праздников из Nager.Date API.
  - **Параметры:**
    - `country` — ISO-2 код страны (например, `US`).
    - `year` — Год (например, `2025`).

**Пример запроса:**
```bash
curl -X 'POST' \
  'http://127.0.0.1:8000/import/nager?country=US&year=2025' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <your_token>' \
  -d ''
```

## Swagger
Документация доступна по адресу: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

