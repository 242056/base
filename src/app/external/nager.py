import httpx
from typing import Any
from src.app.core.http import create_http_client

NAGER_URL = "https://date.nager.at/api/v3/PublicHolidays"


class NagerImporter:
    """Импортер праздников из Nager.Date API."""

    async def fetch_raw(self, year: int, country: str) -> list:
        async with create_http_client() as client:
            response = await client.get(f"{NAGER_URL}/{year}/{country}")
            response.raise_for_status()
            return response.json()

    def normalize(self, raw: list, year: int, country: str, **kwargs) -> list[dict[str, Any]]:
        """
        Нормализует данные праздников к формату TaskDict.

        Args:
            raw: Сырые данные от Nager API (list).
            year: Год праздников.
            country: Код страны.
            **kwargs: Дополнительные параметры.

        Returns:
            list[dict[str, Any]]: Список задач в формате TaskDict.
        """
        tasks = []
        for holiday in raw:
            tasks.append({
                "title": holiday.get("name", "Unnamed Holiday"),
                "date": holiday.get("date", ""),
                "type": "holiday",
                "status": "todo",
                "source": "nager",
                "meta": {
                    "source_id": f"nager_{country}_{holiday.get('date', '')}"
                }
            })
        return tasks