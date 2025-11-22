import uuid
from time import perf_counter

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from src.app.core.logging import request_id_var, user_id_var


class RequestTracingMiddleware(BaseHTTPMiddleware):
    """Middleware для трассировки запросов и добавления служебных заголовков."""

    async def dispatch(self, request: Request, call_next):
        # Читаем X-Request-ID из заголовка; если отсутствует — генерируем UUID4
        header_val = request.headers.get("X-Request-ID")
        request_id = header_val or str(uuid.uuid4())

        # Сохраняем в request.state для использования в маршрутах
        request.state.request_id = request_id
        
        token_req = request_id_var.set(request_id)
        
        
        token_user = user_id_var.set("anon")

        start = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse({"detail": "Internal Server Error"}, status_code=500)
        finally:
            
            request_id_var.reset(token_req)
            user_id_var.reset(token_user)

        duration_ms = int((perf_counter() - start) * 1000)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time"] = str(duration_ms)

        return response
