import hashlib
from src.app.core.config import settings


def make_cache_key(user_id: str, method: str, path: str, query_params: dict) -> str:
    # Сортируем query-параметры для стабильности ключа
    sorted_params = sorted(query_params.items())
    query_str = "&".join(f"{k}={v}" for k, v in sorted_params)
    
    query_hash = hashlib.sha256(query_str.encode()).hexdigest()[:16]

    return f"cache:{settings.APP_ENV}:{user_id}:{method}:{path}:{query_hash}"


def make_cache_index_key(user_id: str, resource: str = "tasks") -> str:
    return f"cache_index:{settings.APP_ENV}:{user_id}:{resource}"
