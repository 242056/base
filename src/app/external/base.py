from typing import Protocol, Any
from urllib.error import HTTPError
import httpx
from aiohttp.abc import HTTPException
from src.app.core.http import create_http_client
import datetime


class ExternalImporter(Protocol):
    """
    Протокол для всех внешних импортеров.
    """

    async def fetch_raw(self, **kwargs) -> dict | list:
        """
        Выполняет HTTP-запрос к внешнему API и возвращает сырые данные.

        Raises:
            httpx.HTTPStatusError: при ошибках HTTP
            httpx.TimeoutException: при таймауте
        """
        async with create_http_client() as client:
            try:
                url = kwargs.pop("url")
                response = await client.get(url, params=kwargs)
                response.raise_for_status()
                return response.json()
            except httpx.TimeoutException:
                raise
            except httpx.HTTPStatusError:
                raise


    def normalize(self, raw: dict | list, **kwargs) -> list[dict[str, Any]]:
        """
        Нормализует сырые данные API к формату TaskDict.

        Returns:
            Список словарей с полями: title, date, type, status, source, meta
        """
        answer = []
        raw_list = raw if isinstance(raw, list) else [raw]

        for item in raw_list:
            temp_dict = {
                "title": item.get("title", "Untitled"),
                "date": item.get("date", "")[:10] if item.get("date") else kwargs.get("default_date", ""),
                "type": item.get("type", kwargs.get("type", "task")),
                "status": item.get("status", kwargs.get("status", "todo")),
                "source": item.get("source", kwargs.get("source", "local")),
                "meta": item.get("meta", kwargs.get("meta", {})),
            }
            answer.append(temp_dict)

        return answer