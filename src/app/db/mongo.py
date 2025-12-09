"""
Legacy модуль для совместимости.

Все зависимости MongoDB теперь управляются через src.app.core.deps.
Этот файл сохранён для обратной совместимости и будет удалён в будущих версиях.
"""
from __future__ import annotations

# Re-export из deps.py для обратной совместимости
from src.app.core.deps import (
    get_tasks_repo,
    get_users_repo,
    create_mongo_indexes,
)

__all__ = [
    "get_tasks_repo",
    "get_users_repo",
    "create_mongo_indexes",
]
