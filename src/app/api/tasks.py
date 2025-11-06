from __future__ import annotations

from datetime import date as date_cls
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.app.core.deps import get_current_user
from src.app.db.mongo import get_tasks_repo
from src.app.db.repositories import TaskDict, TasksRepository
from src.app.models.tasks import TaskCreate, TaskOut, TaskUpdate
from bson.errors import InvalidId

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
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
    date: Optional[date_cls] = Query(default=None),
    type: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
):
    tasks_list = await tasks.list(user_id=user["id"], date_eq=date, type_eq=type, q=q)
    return tasks_list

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
