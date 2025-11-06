from typing import Protocol, Any


class ExternalImporter(Protocol):
    """
    Протокол для всех внешних импортеров.
    """
    async def fetch_raw(self, **kwargs) -> dict | list: ...
    def normalize(self, raw: dict | list, **kwargs) -> list[dict[str, Any]]: ...
