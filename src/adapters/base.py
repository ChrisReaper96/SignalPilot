from dataclasses import dataclass
from typing import Any, Protocol


@dataclass
class AdapterResult:
    status: str
    data: dict[str, Any]
    latency_ms: float = 0
    error: str = ""


class MarketplaceAdapter(Protocol):
    slot: str
    name: str
    creator: str

    async def invoke(self, payload: dict[str, Any]) -> AdapterResult: ...
