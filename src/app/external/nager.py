from typing import Any
from src.app.core.http import create_http_client
from src.app.external.base import ExternalImporter

NAGER_URL = "https://date.nager.at/api/v3/PublicHolidays"


class NagerImporter(ExternalImporter):
    """Импортер праздников из Nager.Date API."""

    async def fetch_raw(self, **kwargs) -> dict | list:
        year = kwargs.get("year")
        country = kwargs.get("country")
        if not year or not isinstance(year, int):
            raise ValueError("Parameter 'year' must be an integer")
        if not country or not isinstance(country, str) or len(country) != 2:
            raise ValueError("Parameter 'country' must be a 2-letter ISO code")

        async with create_http_client() as client:
            response = await client.get(f"{NAGER_URL}/{year}/{country}")
            response.raise_for_status()
            return response.json()

    def normalize(self, raw: dict | list, **kwargs) -> list[dict[str, Any]]:
        country = kwargs.get("country", "")
        tasks = []
        for holiday in raw:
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