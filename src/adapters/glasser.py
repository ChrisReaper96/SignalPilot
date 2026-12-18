import os
from typing import Any

from src.adapters.base import AdapterResult


class GlasserEnrichmentAdapter:
    """Honest integration hook; no API protocol is guessed or called yet."""

    slot = "enrichment"
    name = "Glasser company enrichment hook"
    creator = "Glasser"

    async def invoke(self, payload: dict[str, Any]) -> AdapterResult:
        if not os.getenv("GLASSER_API_KEY"):
            return AdapterResult(
                status="NOT_CONFIGURED",
                data={},
                error="GLASSER_API_KEY is not configured; no request was made.",
            )
        return AdapterResult(
            status="NOT_CONFIGURED",
            data={},
            error="Credentials exist, but the Glasser API contract is not implemented; no request was made.",
        )
