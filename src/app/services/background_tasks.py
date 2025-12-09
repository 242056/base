
import logging
from datetime import datetime, timedelta

from motor.motor_asyncio import AsyncIOMotorClient

from src.app.core.config import settings
from src.app.db.repositories import MotorTasksRepository, MotorUsersRepository

logger = logging.getLogger("scheduler")


async def _get_mongo_db():
    """Получает подключение к MongoDB для фоновых задач."""
    from src.app.core.deps import _mongo_client
    if _mongo_client is None:
        # Fallback: создаём временное подключение
        client = AsyncIOMotorClient(settings.MONGO_DSN)
        return client[settings.MONGO_DB]
    return _mongo_client[settings.MONGO_DB]


async def auto_import_task():
    """
    Автоматический импорт данных из внешних API.
    
    Выполняется по расписанию для всех активных пользователей.
    """
    try:
        logger.info("Starting auto-import task", extra={
            "request_id": "system",
            "user_id": "system"
        })
        
        db = await _get_mongo_db()
        users_repo = MotorUsersRepository(db["users"])
        tasks_repo = MotorTasksRepository(db["tasks"])
        
        # Получаем всех пользователей
        # В реальном проекте можно добавить фильтр по активности
        users_cursor = db["users"].find({})
        users = await users_cursor.to_list(length=None)
        
        imported_count = 0
        user_count = len(users)
        
        # Здесь можно реализовать логику импорта для каждого пользователя
        # Например, импорт погоды по дефолтным координатам
        # Или импорт новостей по подпискам пользователя
        
        # Пример: логируем количество пользователей
        for user in users:
            # Placeholder для будущей логики импорта
            # await import_user_data(user, tasks_repo)
            pass
        
        logger.info(
            f"Auto-import completed: imported {imported_count} tasks from {user_count} users",
            extra={
                "request_id": "system",
                "user_id": "system",
                "imported": imported_count,
                "user_count": user_count
            }
        )
        
    except Exception as e:
        logger.error(
            f"Auto-import failed: {e}",
            exc_info=True,
            extra={
                "request_id": "system",
                "user_id": "system"
            }
        )


async def cleanup_expired_tasks():
    """
    Автоматическая очистка устаревших задач.
    
    Удаляет:
    - Задачи со статусом 'done' старше N дней
    - Задачи с датой в прошлом старше N дней
    """
    try:
        logger.info("Starting cleanup task", extra={
            "request_id": "system",
            "user_id": "system"
        })
        
        db = await _get_mongo_db()
        tasks_collection = db["tasks"]
        
        cutoff_date = datetime.utcnow() - timedelta(days=settings.CLEANUP_EXPIRED_DAYS)
        
        # Удаляем завершённые задачи старше N дней
        result_completed = await tasks_collection.delete_many({
            "status": "done",
            "date": {"$lt": cutoff_date}
        })
        deleted_completed = result_completed.deleted_count
        
        # Удаляем задачи с датой в прошлом (старше N дней)
        result_expired = await tasks_collection.delete_many({
            "date": {"$lt": cutoff_date}
        })
        deleted_expired = result_expired.deleted_count
        
        total_deleted = deleted_completed + deleted_expired
        
        logger.info(
            f"Cleanup completed: removed {total_deleted} expired tasks",
            extra={
                "request_id": "system",
                "user_id": "system",
                "deleted_completed": deleted_completed,
                "deleted_expired": deleted_expired,
                "total_deleted": total_deleted
            }
        )
        
    except Exception as e:
        logger.error(
            f"Cleanup failed: {e}",
            exc_info=True,
            extra={
                "request_id": "system",
                "user_id": "system"
            }
        )


async def check_reminders():
    """
    Проверка напоминаний о предстоящих событиях.
    
    Находит задачи с датой в ближайшие N минут и логирует напоминания.
    В production можно добавить отправку email/push-уведомлений.
    """
    try:
        logger.info("Starting reminders check", extra={
            "request_id": "system",
            "user_id": "system"
        })
        
        db = await _get_mongo_db()
        tasks_collection = db["tasks"]
        
        now = datetime.utcnow()
        reminder_time = now + timedelta(minutes=settings.REMINDER_BEFORE_MINUTES)
        
        # Находим задачи с датой в ближайшие N минут
        upcoming_cursor = tasks_collection.find({
            "date": {
                "$gte": now,
                "$lte": reminder_time
            },
            "status": {"$ne": "done"}  # Только незавершённые
        })
        
        upcoming_tasks = await upcoming_cursor.to_list(length=None)
        
        for task in upcoming_tasks:
            user_id = str(task.get("user_id", "unknown"))
            task_id = str(task.get("_id", "unknown"))
            title = task.get("title", "Untitled")
            
            logger.info(
                f"Reminder: '{title}' in {settings.REMINDER_BEFORE_MINUTES} minutes",
                extra={
                    "request_id": "system",
                    "user_id": user_id,
                    "task_id": task_id,
                    "task_title": title
                }
            )
            
            # Здесь можно добавить:
            # - Отправку email
            # - Push-уведомление
            # - WebSocket-сообщение
        
        if upcoming_tasks:
            logger.info(
                f"Reminders checked: {len(upcoming_tasks)} upcoming tasks found",
                extra={
                    "request_id": "system",
                    "user_id": "system",
                    "upcoming_count": len(upcoming_tasks)
                }
            )
        
    except Exception as e:
        logger.error(
            f"Reminders check failed: {e}",
            exc_info=True,
            extra={
                "request_id": "system",
                "user_id": "system"
            }
        )
