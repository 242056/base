from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.app.core.deps import get_current_user
from src.app.db.mongo import get_tasks_repo
from src.app.db.repositories import TaskDict, TasksRepository
from src.app.services.nager import fetch_nager_public_holidays, normalize_nager_item

router = APIRouter()


@router.post("/nager")
async def import_nager(
    country: Annotated[str, Query(min_length=2, max_length=2, description="ISO-2")],
    year: Annotated[int, Query(ge=1900, le=2100)],
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    try:
        holidays = fetch_nager_public_holidays(year, country)
        normalized_holidays = [normalize_nager_item(item, country) for item in holidays]
        #дедупликация
        inserted_count, inserted_items = await tasks.insert_many_nager(user_id=user["id"], items=normalized_holidays)
        return {
            "inserted_count": inserted_count,
            "inserted_items": inserted_items,
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Unexpected error occurred.")
