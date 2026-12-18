import json
import asyncio
from pathlib import Path
from typing import Any

from src.adapters.base import AdapterResult
from src.adapters.glasser import GlasserEnrichmentAdapter


class AdapterRegistry:
    def __init__(self, config_path: str | Path = "config/marketplace_slots.json") -> None:
        self.config_path = Path(config_path)
        self.config = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.adapters = {"enrichment": GlasserEnrichmentAdapter()}
        self.runtime_status = {slot["slot"]: slot.get("last_status", "NOT_CONFIGURED") for slot in self.config.get("slots", [])}
        self.timeouts = {
            slot["slot"]: float(slot.get("timeout_seconds", 5))
            for slot in self.config.get("slots", [])
        }

    def slot_status(self) -> list[dict[str, Any]]:
        return [
            {**slot, "last_status": self.runtime_status.get(slot["slot"], "NOT_CONFIGURED")}
            for slot in self.config.get("slots", [])
        ]

    def begin_run(self) -> None:
        for adapter in self.adapters.values():
            reset = getattr(adapter, "begin_run", None)
            if reset:
                reset()

    async def invoke(self, slot_name: str, payload: dict[str, Any]) -> AdapterResult:
        adapter = self.adapters.get(slot_name)
        if adapter is None:
            self.runtime_status[slot_name] = "NOT_CONFIGURED"
            return AdapterResult(
                status="NOT_CONFIGURED",
                data={},
                error=f"No adapter is configured for slot {slot_name}.",
            )
        try:
            result = await asyncio.wait_for(
                adapter.invoke(payload), timeout=self.timeouts.get(slot_name, 5)
            )
            self.runtime_status[slot_name] = result.status
            return result
        except TimeoutError as exc:
            self.runtime_status[slot_name] = "TIMEOUT"
            return AdapterResult(status="TIMEOUT", data={}, error=str(exc))
        except Exception as exc:  # Adapter failure must not crash the workflow.
            self.runtime_status[slot_name] = "ERROR"
            return AdapterResult(status="ERROR", data={}, error=type(exc).__name__)
