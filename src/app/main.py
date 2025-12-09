from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from starlette.responses import HTMLResponse
import logging

from src.app.middleware.request_id import RequestTracingMiddleware
from src.app.middleware.logging import LoggingMiddleware
from src.app.cache.redis import cache
from src.app.api.auth import router as auth_router
from src.app.api.importers import router as import_router
from src.app.api.tasks import router as tasks_router
from src.app.core.config import settings
from src.app.core.logging import init_logging, stop_logging
from src.app.core.deps import init_dependencies, close_dependencies, create_mongo_indexes
from src.app.services.scheduler import scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_logging()
    
    # Инициализация пулов соединений (DI)
    await init_dependencies()
    
    # Создание индексов MongoDB
    if os.getenv("DISABLE_MONGO_STARTUP") != "1":
        from src.app.core.deps import _mongo_client
        if _mongo_client is not None:
            db = _mongo_client[settings.MONGO_DB]
            await create_mongo_indexes(db)
    
    # Legacy Redis connection (для обратной совместимости)
    await cache.connect()
    
    # Запуск планировщика фоновых задач
    scheduler.start()

    yield
    
    # Shutdown
    scheduler.shutdown()
    await cache.disconnect()
    await close_dependencies()
    stop_logging()


app = FastAPI(
    title="Student Planner API",
    version="0.3.0",
    openapi_url="/openapi.json",
    docs_url="/docs",
    lifespan=lifespan,
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger = logging.getLogger("api")
    logger.error(
        "Unhandled exception",
        exc_info=exc,
        extra={
            "method": request.method,
            "path": request.url.path,
        }
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error"}
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ALLOW_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(LoggingMiddleware)
app.add_middleware(RequestTracingMiddleware)

app.include_router(auth_router, prefix="/auth", tags=["auth"])
app.include_router(tasks_router, prefix="/tasks", tags=["tasks"])
app.include_router(import_router, prefix="/import", tags=["import"])

templates = Jinja2Templates(directory=str(settings.TEMPLATES_DIR))


@app.get("/ui/tasks", response_class=HTMLResponse, tags=["ui"])
async def ui_tasks():
    html = """<!doctype html><html lang="ru"><head>
      <meta charset="utf-8" />
      <title>Мои задачи — Студенческий планировщик</title>
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <style>body{font-family:system-ui,Segoe UI,Roboto,Arial,sans-serif;margin:2rem}
      table{border-collapse:collapse} td,th{border:1px solid #ddd;padding:.5rem}</style>
    </head><body>
      <h1>Мои задачи</h1>
      <p>Откройте DevTools и выполните авторизацию через API, затем <code>GET /tasks</code>.</p>
    </body></html>"""
    return HTMLResponse(html)
