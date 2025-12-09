
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from src.app.core.config import settings

logger = logging.getLogger("scheduler")


class TaskScheduler:
    """Планировщик фоновых задач."""

    def __init__(self):
        self.scheduler = AsyncIOScheduler()

    def setup_tasks(self):
        """Настройка задач в планировщике."""
        from src.app.services.background_tasks import (
            auto_import_task,
            cleanup_expired_tasks,
            check_reminders
        )

        # Автоматический импорт
        if settings.AUTO_IMPORT_ENABLED:
            self.scheduler.add_job(
                auto_import_task,
                IntervalTrigger(minutes=settings.AUTO_IMPORT_INTERVAL_MINUTES),
                id="auto_import",
                name="Автоматический импорт данных",
                replace_existing=True
            )
            logger.info(
                f"Auto-import task scheduled (every {settings.AUTO_IMPORT_INTERVAL_MINUTES} minutes)"
            )

        # Автоматическая очистка
        if settings.CLEANUP_ENABLED:
            self.scheduler.add_job(
                cleanup_expired_tasks,
                IntervalTrigger(hours=settings.CLEANUP_INTERVAL_HOURS),
                id="cleanup",
                name="Автоматическая очистка устаревших задач",
                replace_existing=True
            )
            logger.info(
                f"Cleanup task scheduled (every {settings.CLEANUP_INTERVAL_HOURS} hours)"
            )

        # Напоминания
        if settings.REMINDERS_ENABLED:
            self.scheduler.add_job(
                check_reminders,
                IntervalTrigger(minutes=settings.REMINDER_CHECK_INTERVAL_MINUTES),
                id="reminders",
                name="Проверка напоминаний",
                replace_existing=True
            )
            logger.info(
                f"Reminders task scheduled (every {settings.REMINDER_CHECK_INTERVAL_MINUTES} minutes)"
            )

    def start(self):
        """Запуск планировщика."""
        if settings.SCHEDULER_ENABLED:
            self.setup_tasks()
            self.scheduler.start()
            logger.info("Scheduler started")
        else:
            logger.info("Scheduler disabled by configuration")

    def shutdown(self):
        """Остановка планировщика."""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Scheduler stopped")


# Глобальный экземпляр планировщика
scheduler = TaskScheduler()
