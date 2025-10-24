import httpx
from typing import Any, Optional
from src.app.core.http import create_http_client
import hashlib
from datetime import date

SPACEFLIGHT_URL = "https://api.spaceflightnewsapi.net/v4/articles"


class NewsImporter:
    """Импортер новостей из Spaceflight News API."""

    async def fetch_raw(self, q: str, from_date: Optional[date] = None, limit: int = 20) -> dict:
        params = {"search": q, "limit": limit}
        if from_date:
            params["published_at_gte"] = from_date.isoformat()
        async with create_http_client() as client:
            response = await client.get(SPACEFLIGHT_URL, params=params)
            response.raise_for_status()
            return response.json()

    def normalize(self, raw: dict, **kwargs) -> list[dict[str, Any]]:
        tasks = []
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