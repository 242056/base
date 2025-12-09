from typing import Any
import httpx
import hashlib
from datetime import date
from src.app.external.base import ExternalImporter

SPACEFLIGHT_URL = "https://api.spaceflightnewsapi.net/v4/articles/"


class NewsImporter(ExternalImporter):
    """Импортер новостей из Spaceflight News API."""

    def __init__(self, http_client: httpx.AsyncClient):
        """
        Инициализация с HTTP-клиентом (DI).
        
        Args:
            http_client: Асинхронный HTTP-клиент из DI
        """
        self.client = http_client

    async def fetch_raw(self, **kwargs) -> dict | list:
        q = kwargs.get("q")
        from_date = kwargs.get("from_date")
        limit = kwargs.get("limit", 20)

        if not q or not isinstance(q, str):
            raise ValueError("Parameter 'q' must be a non-empty string")

        params = {"search": q, "limit": limit}
        if from_date:
            if not isinstance(from_date, date):
                raise ValueError("Parameter 'from_date' must be a date object")
            params["published_at_gte"] = f"{from_date.isoformat()}T00:00:00Z"

        response = await self.client.get(SPACEFLIGHT_URL, params=params)
        response.raise_for_status()
        return response.json()

    def normalize(self, raw: dict | list, **kwargs) -> list[dict[str, Any]]:
        tasks = []
        if isinstance(raw, dict):
            for article in raw.get("results", []):
                article_id = article.get("id")
                url = article.get("url", "")
                source_id = f"spaceflight_{article_id}" if article_id else f"spaceflight_{hashlib.md5(url.encode()).hexdigest()[:8]}"

                tasks.append({
                    "title": article.get("title", "Untitled"),
                    "date": article.get("published_at", "")[:10],
                    "type": "news",
                    "status": "todo",
                    "source": "spaceflight",
                    "meta": {
                        "source_id": source_id,
                        "source_url": url
                    }
                })
        return tasks