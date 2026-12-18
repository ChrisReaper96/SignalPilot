import asyncio
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from src.adapters.glasser import GlasserEnrichmentAdapter
from src.schemas.models import BusinessProfile, EvidenceItem, OpportunityBrief, ScoreFactor, OutreachDraft


def _env(path: Path, *, enabled: bool = True) -> Path:
    path.write_text(
        "\n".join(
            [
                "GLASSER_API_KEY=unit-test-key",
                "GLASSER_PROVIDER=demo-provider",
                "GLASSER_ENDPOINT=company-enrichment",
                f"GLASSER_ENABLED={'true' if enabled else 'false'}",
            ]
        ),
        encoding="utf-8",
    )
    return path


def test_glasser_not_configured_does_not_call_cli(tmp_path: Path):
    calls = []
    adapter = GlasserEnrichmentAdapter(cache_path=tmp_path / "cache.json", env_file=tmp_path / "missing.env", runner=lambda *a, **k: calls.append(a))
    result = asyncio.run(adapter.invoke({"company": "TestCo"}))
    assert result.status == "NOT_CONFIGURED"
    assert calls == []


def test_glasser_success_cache_and_call_cap(tmp_path: Path):
    env_file = _env(tmp_path / ".env")
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, json.dumps({
            "output": {"industry": "fintech", "employee_count": 42},
            "charge_usd": "0.01",
            "run_url": "https://app.glasser.ai/runs/demo",
        }), "")

    adapter = GlasserEnrichmentAdapter(
        cache_path=tmp_path / "cache.json", env_file=env_file, runner=runner, max_calls_per_run=1, cli_path="glasser"
    )
    first = asyncio.run(adapter.invoke({"company": "TestCo"}))
    cached = asyncio.run(adapter.invoke({"company": "TestCo"}))
    capped = asyncio.run(adapter.invoke({"company": "OtherCo"}))
    assert first.status == "OK" and first.data["cost_usd"] == "0.01"
    assert cached.status == "CACHED"
    assert cached.data["cost_usd"] == "0.00"
    assert capped.status == "NOT_CONFIGURED"
    assert len(calls) == 1
    assert "unit-test-key" not in json.dumps(calls)
    assert json.loads((tmp_path / "cache.json").read_text(encoding="utf-8"))


def test_glasser_timeout_and_error_fallbacks(tmp_path: Path):
    env_file = _env(tmp_path / ".env")

    def timeout(command, **kwargs):
        raise subprocess.TimeoutExpired(command, 1)

    timeout_result = asyncio.run(GlasserEnrichmentAdapter(cache_path=tmp_path / "a.json", env_file=env_file, runner=timeout, cli_path="glasser").invoke({"company": "A"}))
    assert timeout_result.status == "TIMEOUT"

    def error(command, **kwargs):
        return subprocess.CompletedProcess(command, 1, "", "private provider detail")

    error_result = asyncio.run(GlasserEnrichmentAdapter(cache_path=tmp_path / "b.json", env_file=env_file, runner=error, cli_path="glasser").invoke({"company": "B"}))
    assert error_result.status == "ERROR"
    assert "private provider detail" not in error_result.error


def _run_result(run_id: str, *, enhanced: bool = False):
    evidence = [EvidenceItem(evidence_id="ev-one", claim="DEMO: signal", source_url="local://seed-data/one")]
    if enhanced:
        evidence.append(EvidenceItem(evidence_id="ev-extra", claim="Enriched firmographics", source_url="https://app.glasser.ai/runs/demo", origin="marketplace:Glasser", creator_credit="Glasser"))
    opportunity = OpportunityBrief(
        opportunity_id="opp-one", company="TestCo", fit_score=70 + (5 if enhanced else 0),
        score_breakdown=[ScoreFactor(name="fit", points=70, reasoning="demo")],
        evidence=evidence, gaps_or_risks=[], recommended_next_action="Review",
    )
    draft = OutreachDraft(opportunity_id="opp-one", channel="email", subject="Hello", body="Hi", recommended_next_action="Review", citations=[])
    return {
        "run_id": run_id,
        "agents": {"scout": SimpleNamespace(name="scout", address="agent1q"), "researcher": SimpleNamespace(name="researcher", address="agent1r"), "strategist": SimpleNamespace(name="strategist", address="agent1s")},
        "data_label": "LOCAL_SEED_DATA", "signals": [], "opportunities": [opportunity], "drafts": [draft], "trace": [], "adapters": [],
    }


def test_api_health_agents_and_slots(monkeypatch):
    from src import api

    monkeypatch.setenv("AGENTVERSE_SCORER_ADDRESS", "agent1qt5d0vqr9gut7ytks8h582unhl9jvucg2xz456t7l2zf2k8ylhat2uu9dfj")
    client = TestClient(api.app)
    health = client.get("/api/health").json()
    assert health["agent_count"] == 3
    assert health["marketplace_slots"]["label"] == "0/3"
    assert health["glasser_status"] == "NOT_CONFIGURED"
    rows = client.get("/api/agents").json()["agents"]
    assert len(rows) == 4  # three local agents plus the supplied scorer address
    assert len({row["address"] for row in rows[:3]}) == 3
    slots = client.get("/api/marketplace-slots").json()
    assert slots["total"] == 3


def test_api_mocked_run_and_compare(monkeypatch):
    from src import api

    client = TestClient(api.app)
    monkeypatch.setattr(api, "run_demo", AsyncMock(return_value=_run_result("run-one")))
    response = client.post("/api/runs", json={"business_profile": {}, "mode": "baseline"})
    assert response.status_code == 200
    assert response.json()["run_id"] == "run-one"
    assert response.json()["opportunities"][0]["company"] == "TestCo"

    monkeypatch.setattr(api, "run_demo", AsyncMock(side_effect=[_run_result("base"), _run_result("enh", enhanced=True)]))
    comparison = client.post("/api/compare", json={"business_profile": {}}).json()
    assert comparison["diff"][0]["score_delta"] == 5
    assert comparison["diff"][0]["creator_credits"] == ["Glasser"]
    assert comparison["diff"][0]["new_evidence"][0]["evidence_id"] == "ev-extra"


def test_api_decision_updates_sqlite_and_audit(monkeypatch, tmp_path: Path):
    from src import api
    from src.audit.logger import AuditLogger
    from src.persistence.store import Store

    store = Store(tmp_path / "test.sqlite")
    store.save_run("r1", "baseline", "LOCAL_SEED_DATA", "2026-01-01T00:00:00Z")
    draft = _run_result("r1")["drafts"][0]
    store.save_draft("r1", draft)
    audit = AuditLogger(tmp_path / "audit.jsonl")
    monkeypatch.setattr(api, "store", store)
    monkeypatch.setattr(api, "audit", audit)
    client = TestClient(api.app)
    approved = client.post("/api/opportunities/opp-one/decision", json={"decision": "APPROVED", "actor": "judge", "note": "reviewed"})
    assert approved.status_code == 200
    assert store.get_draft("opp-one")["status"] == "APPROVED"
    assert client.get("/api/audit").json()["events"][-1]["action"] == "APPROVED"
    rejected = client.post("/api/opportunities/opp-one/decision", json={"decision": "REJECTED", "actor": "judge", "note": "stale"})
    assert rejected.status_code == 200
    assert [item["action"] for item in client.get("/api/audit").json()["events"]] == ["APPROVED", "REJECTED"]
