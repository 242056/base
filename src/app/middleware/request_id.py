import uuid
from time import perf_counter

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class RequestTracingMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request: Request, call_next):
        # Читаем X-Request-ID из заголовка, валидируем как UUID, иначе генерируем новый
        header_val = request.headers.get("X-Request-ID")
        try:
            request_id = str(uuid.UUID(header_val)) if header_val else str(uuid.uuid4())
        except Exception:
            request_id = str(uuid.uuid4())

        # Сохраняем в request.state для использования в маршрутах
        request.state.request_id = request_id
        # Измеряем время обработки (до выполнения маршрута)
        start = perf_counter()
        # Обрабатываем запрос (вызываем следующий middleware или маршрут)
        response = await call_next(request)
        # Вычисляем длительность в миллисекундах
        duration_ms = int((perf_counter() - start) * 1000)

        # Добавляем заголовки в ответ
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time"] = str(duration_ms)

        return response