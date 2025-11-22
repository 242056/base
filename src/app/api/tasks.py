from __future__ import annotations

from datetime import date as date_cls
from typing import Optional
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status, Request, Response
from src.app.core.deps import get_current_user
from src.app.db.mongo import get_tasks_repo
from src.app.db.repositories import TasksRepository
from src.app.models.tasks import TaskCreate, TaskOut, TaskUpdate
from src.app.cache.service import get_cached_response, set_cached_response, invalidate_user_cache
from src.app.core.config import settings

router = APIRouter()
logger = logging.getLogger("api")


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    request: Request,
    payload: TaskCreate,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    task = await tasks.create(user_id=user["id"], data=payload.model_dump())
    
    # Инвалидация кеша
    await invalidate_user_cache(user["id"], resource="tasks")
    
    # Логирование
    logger.info("Task created", extra={
        "method": request.method,
        "path": request.url.path,
        "user_id": user["id"],
        "task_id": task["id"]
    })
    
    return task

@router.get("", response_model=list[TaskOut])
async def list_tasks(
        request: Request,
        response: Response,
        tasks: TasksRepository = Depends(get_tasks_repo),
        user=Depends(get_current_user),
        date: Optional[date_cls] = Query(default=None),
        type_: Optional[str] = Query(default=None, alias="type"),
        q: Optional[str] = Query(default=None),
):

    # Проверяем наличие Cache-Control: no-cache
    cache_control = request.headers.get("Cache-Control", "")
    force_refresh = "no-cache" in cache_control.lower()

    # Формируем параметры запроса для кеша
    query_params = {}
    if date is not None:
        query_params["date"] = str(date)
    if type_ is not None:
        query_params["type"] = type_
    if q is not None:
        query_params["q"] = q

    # Проверяем кеш
    cached_data, is_hit = await get_cached_response(
        request=request,
        user_id=user["id"],
        method=request.method,
        path=request.url.path,
        query_params=query_params,
        ttl=settings.CACHE_TTL_TASKS_SECONDS,
        force_refresh=force_refresh
    )
    
    if is_hit and cached_data is not None:
        response.headers["X-Cache"] = "HIT"
        return cached_data

    # Обрабатываем запрос
    user_tasks = await tasks.list(user["id"], date_eq=date, type_eq=type_, q=q)

    # Сохраняем в кеш
    await set_cached_response(
        user_id=user["id"],
        method=request.method,
        path=request.url.path,
        query_params=query_params,
        value=user_tasks,
        ttl=settings.CACHE_TTL_TASKS_SECONDS,
        resource="tasks"
    )

    response.headers["X-Cache"] = "MISS"
    return user_tasks

@router.get("/{task_id}", response_model=TaskOut)
async def get_task(task_id: str, tasks: TasksRepository = Depends(get_tasks_repo), user=Depends(get_current_user)):
    task = await tasks.get(user_id=user["id"], task_id=task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task

@router.patch("/{task_id}", response_model=TaskOut)
async def update_task(
    request: Request,
    task_id: str,
    patch: TaskUpdate,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    task = await tasks.update(user_id=user["id"], task_id=task_id, patch=patch.model_dump(exclude_unset=True))
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    
    # Инвалидация кеша
    await invalidate_user_cache(user["id"], resource="tasks")
    
    # Логирование
    logger.info("Task updated", extra={
        "method": request.method,
        "path": request.url.path,
        "user_id": user["id"],
        "task_id": task_id
    })
    
    return task

@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    request: Request,
    task_id: str,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user)
):
    success = await tasks.delete(user_id=user["id"], task_id=task_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
        
    # Инвалидация кеша
    await invalidate_user_cache(user["id"], resource="tasks")
    
    # Логирование
    logger.info("Task deleted", extra={
        "method": request.method,
        "path": request.url.path,
        "user_id": user["id"],
        "task_id": task_id
    })
