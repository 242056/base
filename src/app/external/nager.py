from typing import Any
import httpx
from src.app.external.base import ExternalImporter

NAGER_URL = "https://date.nager.at/api/v3/PublicHolidays"


class NagerImporter(ExternalImporter):
    """Импортер праздников из Nager.Date API."""

    def __init__(self, http_client: httpx.AsyncClient):
        """
        Инициализация с HTTP-клиентом (DI).
        
        Args:
            http_client: Асинхронный HTTP-клиент из DI
        """
        self.client = http_client

    async def fetch_raw(self, **kwargs: Any) -> dict | list:
        year = kwargs.get("year")
        country = kwargs.get("country")

        if not isinstance(year, int) or not isinstance(country, str):
            raise ValueError("неверные параметры year или country")

        response = await self.client.get(f"{NAGER_URL}/{year}/{country}")
        response.raise_for_status()
        return response.json()

    def normalize(self, raw: dict | list, **kwargs) -> list[dict[str, Any]]:
        if not isinstance(raw, list):
            return []
        country = kwargs.get("country", "")
        tasks = []
        for holiday in raw:
            if not isinstance(holiday, dict):
                continue
            tasks.append({
                "title": holiday.get("name", "Untitled"),
                "date": holiday.get("date", ""),
                "type": "holiday",
                "status": "todo",
                "source": "nager",
                "meta": {
                    "source_id": f"nager_{country}_{holiday.get('date')}",
                    "source_url": ""
                }
            })
        return tasks