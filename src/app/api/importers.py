from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.app.core.deps import get_current_user
from src.app.db.mongo import get_tasks_repo
from src.app.db.repositories import TasksRepository

router = APIRouter()


from fastapi.security import HTTPBearer
from src.app.external.nager import NagerImporter
from src.app.external.weather_open_meteo import WeatherImporter
from src.app.external.news_spaceflight import NewsImporter
from src.app.models.tasks import ImportResult, WeatherImportRequest, NewsImportRequest
from src.app.external.import_service import execute_import
import httpx
import pydantic

security = HTTPBearer()

@router.post("/nager", response_model=ImportResult)
async def import_nager(
    country: Annotated[str, Query(min_length=2, max_length=2, description="ISO-2")],
    year: Annotated[int, Query(ge=1900, le=2100)],
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
    _=Depends(security),
):
    try:
        importer = NagerImporter()
        result = await execute_import(
            importer=importer,
            user_id=user["id"],
            tasks_repo=tasks,
            fetch_kwargs={"country": country, "year": year},
            normalize_kwargs={"country": country}
        )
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
    request: WeatherImportRequest,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
    _=Depends(security),
):
    try:
        importer = WeatherImporter()
        result = await execute_import(
            importer=importer,
            user_id=user["id"],
            tasks_repo=tasks,
            fetch_kwargs={"lat": request.lat, "lon": request.lon, "days": request.days},
            normalize_kwargs={"lat": request.lat, "lon": request.lon, "hot_from": request.hot_from, "cold_to": request.cold_to}
        )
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
    request: NewsImportRequest,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
    _=Depends(security),
):
    try:
        importer = NewsImporter()
        result = await execute_import(
            importer=importer,
            user_id=user["id"],
            tasks_repo=tasks,
            fetch_kwargs={"q": request.q, "from_date": request.from_, "limit": request.limit},
            normalize_kwargs={}
        )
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