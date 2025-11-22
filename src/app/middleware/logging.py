import time
import logging
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from fastapi import Request, Response

logger = logging.getLogger("middleware")

class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start_time = time.time()
        try:
            response = await call_next(request)
            process_time = (time.time() - start_time) * 1000
            
            logger.info(
                "Request completed",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round(process_time, 2)
                }
            )
            return response
        except Exception as e:
            # Мы не логируем ошибку здесь, так как она будет обработана 
            # и залогирована в глобальном exception handler'е.
            # Но мы можем залогировать факт того, что запрос упал, если нужно.
            # Пока просто пробрасываем.
            raise e
