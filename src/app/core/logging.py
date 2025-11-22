from __future__ import annotations

import atexit
import logging
import logging.handlers
import queue
import re
import sys
from contextvars import ContextVar
from pathlib import Path
from typing import Optional

from pythonjsonlogger import jsonlogger

from src.app.core.config import settings

request_id_var: ContextVar[str] = ContextVar("request_id", default="system")
user_id_var: ContextVar[str] = ContextVar("user_id", default="system")


class ContextCatchFilter(logging.Filter):
    """
    Внедряет контекстные переменные (request_id, user_id) в LogRecord,
    чтобы JsonFormatter мог их подхватить.
    """
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        record.user_id = user_id_var.get()
        return True


class JSONFormatter(logging.Formatter):
    """
    Форматер для структурированного JSON-логирования.
    
    Формирует JSON-объект с полями:
    - time: время события в ISO 8601
    - level: уровень логирования
    - logger: имя логгера
    - message: текстовое сообщение
    - request_id: ID запроса из контекста
    - user_id: ID пользователя из контекста
    - method, path, status, duration_ms: HTTP-контекст (если есть)
    - error, stack: информация об ошибках (если есть exc_info)
    """
    
    def format(self, record: logging.LogRecord) -> str:
        import json
        from datetime import datetime
        
        # Базовые поля
        log_obj = {
            "time": datetime.utcfromtimestamp(record.created).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "system"),
            "user_id": getattr(record, "user_id", "system"),
        }
        
        # HTTP-контекст (если есть)
        if hasattr(record, "method"):
            log_obj["method"] = record.method
        if hasattr(record, "path"):
            log_obj["path"] = record.path
        if hasattr(record, "status"):
            log_obj["status"] = record.status
        if hasattr(record, "duration_ms"):
            log_obj["duration_ms"] = record.duration_ms
            
        # Информация об ошибках
        if record.exc_info:
            log_obj["error"] = record.exc_info[0].__name__ if record.exc_info[0] else "Unknown"
            if record.exc_text:
                log_obj["stack"] = record.exc_text
            else:
                log_obj["stack"] = self.formatException(record.exc_info)
        
        return json.dumps(log_obj, ensure_ascii=False)


class SensitiveDataFilter(logging.Filter):
    """
    Маскирует чувствительные данные (пароли, токены) в логах.
    """
    def __init__(self, name: str = ""):
        super().__init__(name)
        self.patterns = [
            r'(password["\']?\s*[:=]\s*["\'])([^"\']*)(["\'])',
            r'(token["\']?\s*[:=]\s*["\'])([^"\']*)(["\'])',
            r'(access_token["\']?\s*[:=]\s*["\'])([^"\']*)(["\'])',
            r'(refresh_token["\']?\s*[:=]\s*["\'])([^"\']*)(["\'])',
            r'(Authorization["\']?\s*[:=]\s*["\']Bearer\s+)([^"\']*)(["\'])',
        ]
        self.compiled_patterns = [re.compile(p, re.IGNORECASE) for p in self.patterns]

    def filter(self, record: logging.LogRecord) -> bool:
        if not isinstance(record.msg, str):
            return True
        
        message = record.msg
        for pattern in self.compiled_patterns:
            message = pattern.sub(r'\1******\3', message)
        
        record.msg = message
        return True

_log_queue: Optional[queue.Queue] = None
_queue_listener: Optional[logging.handlers.QueueListener] = None


def init_logging() -> None:
    """
    Инициализирует асинхронное структурированное логирование.
    """
    global _log_queue, _queue_listener

    log_path = Path(settings.LOG_FILE_PATH)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    _log_queue = queue.Queue(-1)

    handlers: list[logging.Handler] = []

    stream_handler = logging.StreamHandler(sys.stdout)
    handlers.append(stream_handler)

    file_handler = logging.handlers.RotatingFileHandler(
        filename=settings.LOG_FILE_PATH,
        maxBytes=settings.LOG_ROTATE_MB * 1024 * 1024,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8"
    )
    handlers.append(file_handler)

    if settings.LOG_FORMAT == "json":
        formatter = JSONFormatter()
    else:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

    
    context_filter = ContextCatchFilter()
    sensitive_filter = SensitiveDataFilter()

    for handler in handlers:
        handler.setFormatter(formatter)
        handler.addFilter(context_filter)  # Первым - контекстный фильтр
        handler.addFilter(sensitive_filter) # Вторым - фильтр безопасности
        handler.setLevel(settings.LOG_LEVEL)

    _queue_listener = logging.handlers.QueueListener(_log_queue, *handlers, respect_handler_level=True)
    _queue_listener.start()

    queue_handler = logging.handlers.QueueHandler(_log_queue)

    root_logger = logging.getLogger()
    root_logger.setLevel(settings.LOG_LEVEL)
    
    root_logger.handlers = []
    root_logger.addHandler(queue_handler)


def stop_logging() -> None:
    """
    Останавливает слушателя очереди.
    """
    global _queue_listener
    if _queue_listener:
        _queue_listener.stop()
        _queue_listener = None


atexit.register(stop_logging)