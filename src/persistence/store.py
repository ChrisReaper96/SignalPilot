import json
import sqlite3
from pathlib import Path
from typing import Any


class Store:
    def __init__(self, path: str | Path = "data/signalpilot.sqlite") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL,
                    data_label TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS opportunities (
                    opportunity_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES runs(run_id)
                );
                CREATE TABLE IF NOT EXISTS drafts (
                    opportunity_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'PENDING',
                    payload_json TEXT NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES runs(run_id)
                );
                CREATE TABLE IF NOT EXISTS trace_events (
                    run_id TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY(run_id, seq)
                );
                """
            )

    def save_run(self, run_id: str, mode: str, data_label: str, created_at: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO runs(run_id, mode, data_label, created_at) VALUES (?, ?, ?, ?)",
                (run_id, mode, data_label, created_at),
            )

    def save_opportunity(self, run_id: str, opportunity: Any) -> None:
        payload = opportunity.json()
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO opportunities(opportunity_id, run_id, payload_json) VALUES (?, ?, ?)",
                (opportunity.opportunity_id, run_id, payload),
            )

    def save_draft(self, run_id: str, draft: Any, status: str = "PENDING") -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO drafts(opportunity_id, run_id, status, payload_json) VALUES (?, ?, ?, ?)",
                (draft.opportunity_id, run_id, status, draft.json()),
            )

    def save_trace(self, event: Any) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO trace_events(run_id, seq, payload_json) VALUES (?, ?, ?)",
                (event.run_id, event.seq, event.json()),
            )

    def set_draft_status(self, opportunity_id: str, status: str) -> None:
        if status not in {"APPROVED", "REJECTED"}:
            raise ValueError("status must be APPROVED or REJECTED")
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE drafts SET status = ? WHERE opportunity_id = ?",
                (status, opportunity_id),
            )
            if cursor.rowcount != 1:
                raise KeyError(opportunity_id)

    def fetch_trace(self, run_id: str) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload_json FROM trace_events WHERE run_id = ? ORDER BY seq",
                (run_id,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            run = connection.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            if run is None:
                return None
            opportunities = connection.execute(
                "SELECT payload_json FROM opportunities WHERE run_id = ? ORDER BY opportunity_id", (run_id,)
            ).fetchall()
            drafts = connection.execute(
                "SELECT opportunity_id, status, payload_json FROM drafts WHERE run_id = ? ORDER BY opportunity_id", (run_id,)
            ).fetchall()
        return {
            **dict(run),
            "opportunities": [json.loads(row["payload_json"]) for row in opportunities],
            "drafts": [
                {"status": row["status"], **json.loads(row["payload_json"])}
                for row in drafts
            ],
            "trace": self.fetch_trace(run_id),
        }

    def get_draft(self, opportunity_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT status, payload_json FROM drafts WHERE opportunity_id = ?", (opportunity_id,)
            ).fetchone()
        if row is None:
            return None
        return {"status": row["status"], **json.loads(row["payload_json"])}

    def list_runs(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT run_id, mode, data_label, created_at FROM runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]
