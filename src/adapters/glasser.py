"""Cost-capped Glasser adapter using the official `glasser run` client.

Endpoint/provider selection is intentionally configuration-driven: Glasser's
catalog and pricing change, and a run is billable. No search or run is made by
the application unless the user enables and configures it.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from dotenv import dotenv_values

from src.adapters.base import AdapterResult


class GlasserEnrichmentAdapter:
    slot = "enrichment"
    name = "Glasser enrichment adapter"
    creator = "Glasser"

    def __init__(
        self,
        *,
        cache_path: str | Path = "data/glasser_cache.json",
        runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
        enabled: bool | None = None,
        max_calls_per_run: int | None = None,
        env_file: str | Path | None = None,
        cli_path: str | None = None,
    ) -> None:
        self.cache_path = Path(cache_path)
        self.runner = runner or subprocess.run
        self.env_file = Path(env_file) if env_file else Path(__file__).resolve().parents[2] / ".env"
        self.cli_path = cli_path
        self.settings = {k: str(v) for k, v in dotenv_values(self.env_file).items() if v is not None}
        self.enabled = (
            self.settings.get("GLASSER_ENABLED", "false").lower() == "true"
            if enabled is None
            else enabled
        )
        self.max_calls_per_run = max_calls_per_run if max_calls_per_run is not None else int(
            self.settings.get("GLASSER_MAX_CALLS_PER_RUN", "3")
        )
        self.calls_this_run = 0

    def begin_run(self) -> None:
        self.calls_this_run = 0

    @property
    def configured(self) -> bool:
        self.settings = {k: str(v) for k, v in dotenv_values(self.env_file).items() if v is not None}
        return bool(
            self.enabled
            and self.settings.get("GLASSER_API_KEY")
            and self.settings.get("GLASSER_PROVIDER")
            and self.settings.get("GLASSER_ENDPOINT")
            and (self.cli_path or shutil.which("glasser"))
        )

    def _load_cache(self) -> dict[str, Any]:
        try:
            return json.loads(self.cache_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (json.JSONDecodeError, OSError):
            return {}

    def _write_cache(self, cache: dict[str, Any]) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.cache_path.with_suffix(self.cache_path.suffix + ".tmp")
        temporary.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.cache_path)

    @staticmethod
    def _parse_cli_json(stdout: str) -> dict[str, Any]:
        payload = json.loads(stdout)
        if not isinstance(payload, dict):
            raise ValueError("Glasser CLI JSON result was not an object")
        return payload

    async def invoke(self, payload: dict[str, Any]) -> AdapterResult:
        # The API key is deliberately sourced only from the repo-local .env file.
        self.settings = {k: str(v) for k, v in dotenv_values(self.env_file).items() if v is not None}
        api_key = self.settings.get("GLASSER_API_KEY", "")
        provider = self.settings.get("GLASSER_PROVIDER", "").strip()
        endpoint = self.settings.get("GLASSER_ENDPOINT", "").strip()
        if os.getenv("PYTEST_CURRENT_TEST") and self.runner is subprocess.run:
            return AdapterResult(
                status="NOT_CONFIGURED",
                data={},
                error="Live Glasser calls are disabled during pytest; no request was made.",
            )
        cache_key = hashlib.sha256(
            json.dumps({"provider": provider, "endpoint": endpoint, "input": payload}, sort_keys=True).encode()
        ).hexdigest()
        if not api_key or not provider or not endpoint or not self.enabled:
            return AdapterResult(
                status="NOT_CONFIGURED",
                data={},
                error="Glasser is disabled or missing key/provider/endpoint configuration; no request was made.",
            )
        cache = self._load_cache()
        if cache_key in cache:
            item = cache[cache_key]
            cached_data = dict(item["data"])
            original_cost = cached_data.get("cost_usd")
            cached_data["cost_usd"] = "0.00"
            if original_cost is not None:
                cached_data["original_cost_usd"] = str(original_cost)
            return AdapterResult(status="CACHED", data=cached_data, latency_ms=0, error="")
        if self.calls_this_run >= self.max_calls_per_run:
            return AdapterResult(
                status="NOT_CONFIGURED",
                data={},
                error=f"Per-run Glasser call cap ({self.max_calls_per_run}) reached; no request was made.",
            )
        cli = self.cli_path or shutil.which("glasser")
        if not cli:
            return AdapterResult(status="ERROR", data={}, error="Official Glasser CLI is not installed.")

        self.calls_this_run += 1
        started = time.perf_counter()
        command = [
            cli,
            "run",
            "-p",
            provider,
            "-e",
            endpoint,
            "-i",
            json.dumps(payload, separators=(",", ":")),
            "--json",
            "--wait",
            "--idempotency-key",
            str(uuid.uuid4()),
        ]
        try:
            completed = await asyncio.wait_for(
                asyncio.to_thread(
                    self.runner,
                    command,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=25,
                    env={**os.environ, "GLASSER_API_KEY": api_key},
                ),
                timeout=30,
            )
            latency = (time.perf_counter() - started) * 1000
            if completed.returncode != 0:
                return AdapterResult(
                    status="ERROR",
                    data={},
                    latency_ms=latency,
                    error=f"Glasser CLI exited {completed.returncode}; response omitted to protect sensitive data.",
                )
            response = self._parse_cli_json(completed.stdout)
            run_status = str(response.get("status", "")).upper()
            if run_status in {"FAILED", "STOPPED"}:
                return AdapterResult(
                    status="ERROR",
                    data={},
                    latency_ms=latency,
                    error=f"Glasser run ended with status {run_status}; result was not cached.",
                )
            result_data = response.get("output", response)
            if not isinstance(result_data, dict):
                result_data = {"result": result_data}
            cost = response.get("charge_usd")
            if cost is None:
                cost = response.get("charge")
            if cost is None and isinstance(response.get("request_charge"), dict):
                cost = response["request_charge"].get("charge_usd")
            safe_data = {"result": result_data}
            if cost is not None:
                safe_data["cost_usd"] = str(cost)
            run_url = response.get("run_url")
            if run_url:
                safe_data["run_url"] = run_url
            cache[cache_key] = {"data": safe_data, "cached_at": time.time()}
            self._write_cache(cache)
            return AdapterResult(status="OK", data=safe_data, latency_ms=latency)
        except (asyncio.TimeoutError, subprocess.TimeoutExpired):
            return AdapterResult(status="TIMEOUT", data={}, latency_ms=(time.perf_counter() - started) * 1000, error="Glasser request timed out.")
        except (json.JSONDecodeError, ValueError, OSError) as exc:
            return AdapterResult(status="ERROR", data={}, latency_ms=(time.perf_counter() - started) * 1000, error=type(exc).__name__)
