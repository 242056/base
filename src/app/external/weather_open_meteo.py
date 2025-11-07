import httpx
from typing import Any
from src.app.core.http import create_http_client
from src.app.external.base import ExternalImporter

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

class WeatherImporter(ExternalImporter):
    """Импортер погоды из Open-Meteо API."""

    async def fetch_raw(self, **kwargs) -> dict | list:
        lat = kwargs.get("lat")
        lon = kwargs.get("lon")
        days = kwargs.get("days", 7)
        request_id = kwargs.get("request_id")

        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "temperature_2m_max,temperature_2m_min",
            "forecast_days": days
        }
        async with create_http_client(request_id=request_id) as client:
            response = await client.get(WEATHER_URL, params=params)
            response.raise_for_status()
            return response.json()

    def normalize(self, raw: dict | list, **kwargs) -> list[dict[str, Any]]:
        lat = kwargs.get("lat", 0.0)
        lon = kwargs.get("lon", 0.0)
        hot_from = kwargs.get("hot_from", 25.0)
        cold_to = kwargs.get("cold_to", 10.0)

        tasks = []
        daily = raw.get("daily", {})
        dates = daily.get("time", [])
        temp_max = daily.get("temperature_2m_max", [])
        temp_min = daily.get("temperature_2m_min", [])

        for i, day in enumerate(dates):
            temp = temp_max[i] if i < len(temp_max) else None
            if temp is None:
                continue
            title = "Weather update"
            if temp >= hot_from:
                title = f"Hot day warning ({temp}°C)"
            elif temp <= cold_to:
                title = f"Cold day warning ({temp}°C)"
            tasks.append({
                "title": title,
                "date": day,
                "type": "weather",
                "status": "todo",
                "source": "openmeteo",
                "meta": {
                    "source_id": f"openmeteo_{lat}_{lon}_{day}",
                    "source_url": ""
                }
            })
        return tasks