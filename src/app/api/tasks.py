from __future__ import annotations

from datetime import date as date_cls
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from src.app.core.deps import get_current_user
from src.app.db.mongo import get_tasks_repo
from src.app.db.repositories import TaskDict, TasksRepository
from src.app.models.tasks import TaskCreate, TaskOut, TaskUpdate
from bson.errors import InvalidId


from fastapi import Request
from fastapi.responses import JSONResponse
from src.app.cache.service import get_cached_response, set_cached_response
from src.app.cache.redis import cache
from src.app.core.config import settings

router = APIRouter()


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    task = await tasks.create(user_id=user["id"], data=payload.dict())
    return task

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
    cache_control = request.headers.get("Cache-Control", "")
    force_refresh = "no-cache" in cache_control.lower()

    # Формируем ключ кеша
    query_params = {}
    if date is not None:
        query_params["date"] = str(date)
    if type is not None:
        query_params["type"] = type
    if q is not None:
        query_params["q"] = q

    cache_key = cache._make_key_(
        user_id=user["id"],
        method=request.method,
        path=request.url.path,
        query_params=query_params
    )
    # Проверяем кеш
    cached_data, is_hit = await get_cached_response(
        request=request,
        cache_key=cache_key,
        ttl=settings.CACHE_TTL_TASKS_SECONDS,
        force_refresh=force_refresh
    )
    if is_hit:
        response = JSONResponse(content=cached_data)
        response.headers["X-Cache-Hit"] = str(is_hit).lower()
        return response

    # Обрабатываем запрос
    user_tasks = await tasks.list(user["id"], date_eq=date, type_eq=type, q=q)
    if not user_tasks:
        raise HTTPException(
            status_code=404,
            detail="No tasks found",
        )

    # Сохраняем в кеш (user_tasks уже список словарей)
    await set_cached_response(cache_key, user_tasks, ttl=settings.CACHE_TTL_TASKS_SECONDS)
    # Возвращаем ответ с заголовком

    response = JSONResponse(content=user_tasks)
    response.headers["X-Cache-Hit"] = str(False).lower()
    return response

@router.get("/{task_id}", response_model=TaskOut)
async def get_task(task_id: str, tasks: TasksRepository = Depends(get_tasks_repo), user=Depends(get_current_user)):
    task = await tasks.get(user_id=user["id"], task_id=task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task

@router.patch("/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: str,
    patch: TaskUpdate,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    task = await tasks.update(user_id=user["id"], task_id=task_id, patch=patch.dict(exclude_unset=True))
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task

@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: str, tasks: TasksRepository = Depends(get_tasks_repo), user=Depends(get_current_user)):
    success = await tasks.delete(user_id=user["id"], task_id=task_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
