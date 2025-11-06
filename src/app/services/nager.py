from __future__ import annotations

import re
from typing import Any, Dict, List

import requests

NAGER_BASE_URL = "https://date.nager.at/api/v3/PublicHolidays"


def fetch_nager_public_holidays(year: int, country: str) -> List[Dict[str, Any]]:
    url = f"{NAGER_BASE_URL}/{year}/{country}"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as e:
        raise ValueError(f"Failed to fetch public holidays: {response.text}")
    except requests.RequestException as e:
        raise ValueError(f"Request error: {str(e)}")


_slug_non_alnum = re.compile(r"[^a-z0-9]+")
_slug_multi_underscore = re.compile(r"_+")


def slugify(text: str, *, max_len: int = 40) -> str:
    t = text.lower()
    t = _slug_non_alnum.sub("_", t)
    t = _slug_multi_underscore.sub("_", t).strip("_")
    if len(t) > max_len:
        t = t[:max_len].rstrip("_")
    return t or "item"


def normalize_nager_item(item: Dict[str, Any], country: str) -> Dict[str, Any]:
    title = str(item.get("localName") or item.get("name") or "").strip() or "Holiday"
    date_iso = str(item.get("date") or "")[:10]

    # Проверка корректности данных
    if not date_iso:
        raise ValueError("Invalid date format in Nager.Date response")
    if not title:
        raise ValueError("Invalid title in Nager.Date response")

    slug = slugify(title)
    source_id = f"nager_{country}_{date_iso}_{slug}"
    return {
        "title": title,
        "date": date_iso,
        "type": "holiday",
        "status": "todo",
        "source": "nager",
        "meta": {"source_id": source_id},
    }
