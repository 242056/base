from __future__ import annotations

from typing import Annotated
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status, Request
from fastapi.security import HTTPBearer
import httpx
import pydantic

from src.app.core.deps import get_current_user
from src.app.db.mongo import get_tasks_repo
from src.app.db.repositories import TasksRepository
from src.app.cache.service import invalidate_user_cache
from src.app.external.nager import NagerImporter
from src.app.external.weather_open_meteo import WeatherImporter
from src.app.external.news_spaceflight import NewsImporter
from src.app.models.tasks import ImportResult, WeatherImportRequest, NewsImportRequest
from src.app.external.import_service import execute_import

router = APIRouter()
logger = logging.getLogger("api")
security = HTTPBearer()


@router.post("/nager", response_model=ImportResult)
async def import_nager(
    request: Request,
    country: Annotated[str, Query(min_length=2, max_length=2, description="ISO-2")],
    year: Annotated[int, Query(ge=1900, le=2100)],
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
    _=Depends(security),
):
    try:
        importer = NagerImporter()
        request_id = request.state.request_id
        result = await execute_import(
            importer=importer,
            user_id=user["id"],
            tasks_repo=tasks,
            fetch_kwargs={"country": country, "year": year, "request_id": request_id},
            normalize_kwargs={"country": country}
        )
        
        # Инвалидация кеша
        await invalidate_user_cache(user["id"], resource="tasks")
        
        # Логирование
        logger.info("Nager import completed", extra={
            "method": request.method,
            "path": request.url.path,
            "user_id": user["id"],
            "imported": result.imported
        })
        
        return result
    except httpx.TimeoutException:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="External API timeout")
    except httpx.HTTPStatusError as e:
        if e.response.status_code >= 500:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="External API server error")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid request to external API")
    except pydantic.ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Unexpected error occurred")


@router.post("/weather", response_model=ImportResult)
async def import_weather(
    request: Request,
    request_body: WeatherImportRequest,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    try:
        request_id = request.state.request_id
        result = await execute_import(
            importer=WeatherImporter(),
            tasks_repo=tasks,
            user_id=user["id"],
            fetch_kwargs={**request_body.model_dump(), "request_id": request_id},
            normalize_kwargs=request_body.model_dump(),
        )
        
        # Инвалидация кеша
        await invalidate_user_cache(user["id"], resource="tasks")
        
        # Логирование
        logger.info("Weather import completed", extra={
            "method": request.method,
            "path": request.url.path,
            "user_id": user["id"],
            "imported": result.imported
        })
        
        return result
    except httpx.TimeoutException:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="External API timeout")
    except httpx.HTTPStatusError as e:
        if e.response.status_code >= 500:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="External API server error")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid request to external API")
    except pydantic.ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Unexpected error occurred")


@router.post("/news", response_model=ImportResult)
async def import_news(
    request: Request,
    request_body: NewsImportRequest,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    try:
        request_id = request.state.request_id
        data = request_body.model_dump()
        result = await execute_import(
            importer=NewsImporter(),
            tasks_repo=tasks,
            user_id=user["id"],
            fetch_kwargs={
                "q": data["q"],
                "from_date": data["from_"],
                "limit": data["limit"],
                "request_id": request_id
            },
            normalize_kwargs=data,
        )
        
        # Инвалидация кеша
        await invalidate_user_cache(user["id"], resource="tasks")
        
        # Логирование
        logger.info("News import completed", extra={
            "method": request.method,
            "path": request.url.path,
            "user_id": user["id"],
            "imported": result.imported
        })
        
        return result
    except httpx.TimeoutException:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="External API timeout")
    except httpx.HTTPStatusError as e:
        if e.response.status_code >= 500:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="External API server error")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid request to external API")
    except pydantic.ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Unexpected error occurred")