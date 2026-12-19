from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from uagents import Agent

from src.adapters.registry import AdapterRegistry
from src.audit.logger import AuditLogger
from src.orchestration import ROOT, _seed, run_demo
from src.persistence.store import Store
from src.schemas.models import BusinessProfile

load_dotenv(ROOT / ".env")
store = Store(ROOT / "data" / "signalpilot.sqlite")
audit = AuditLogger(ROOT / "data" / "audit.jsonl")
adapters = AdapterRegistry(ROOT / "config" / "marketplace_slots.json")

app = FastAPI(title="SignalPilot API", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class RunRequest(BaseModel):
    business_profile: dict[str, Any] = Field(default_factory=dict)
    mode: Literal["baseline", "enhanced"] = "baseline"


class DecisionRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    actor: str = Field(min_length=1, max_length=120)
    note: str = Field(default="", max_length=2000)


def _profile(request: RunRequest, mode: Literal["baseline", "enhanced"] | None = None) -> BusinessProfile:
    raw = dict(request.business_profile)
    raw["mode"] = mode or request.mode
    try:
        return BusinessProfile.parse_obj(raw)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Invalid business_profile") from exc


def _agent_rows() -> list[dict[str, str]]:
    specs = [
        ("scout", "Signal Scout", "Finds public business signals", "SCOUT_SEED"),
        ("researcher", "Account Researcher", "Validates fit and explains opportunity scores", "RESEARCHER_SEED"),
        ("strategist", "Outreach Strategist", "Drafts evidence-linked next steps", "STRATEGIST_SEED"),
    ]
    rows = []
    for name, role, description, seed_name in specs:
        agent = Agent(name=name.lower().replace(" ", "-"), seed=_seed(seed_name))
        rows.append({"name": name, "role": role, "address": agent.address, "origin": "original", "description": description})
    return rows


def _glasser_configured() -> bool:
    adapter = adapters.adapters.get("enrichment")
    return bool(adapter and getattr(adapter, "configured", False))


def _audit_rows(limit: int = 100) -> list[dict[str, Any]]:
    path = audit.path
    try:
        lines = path.read_text(encoding="utf-8").splitlines()[-limit:]
        return [json.loads(line) for line in lines if line.strip()]
    except FileNotFoundError:
        return []


@app.get("/api/health")
async def health() -> dict[str, Any]:
    slots = adapters.slot_status()
    configured = sum(1 for slot in slots if slot.get("name") and slot.get("endpoint_or_address"))
    return {
        "status": "ok",
        "agent_count": 3,
        "data_mode": os.getenv("DATA_MODE", "local_demo"),
        "glasser_status": "CONFIGURED" if _glasser_configured() else "NOT_CONFIGURED",
        "marketplace_slots": {"configured": configured, "total": len(slots), "label": f"{configured}/{len(slots)}"},
    }


@app.get("/api/agents")
async def agents_endpoint() -> dict[str, Any]:
    rows = _agent_rows()
    scorer_address = os.getenv("AGENTVERSE_SCORER_ADDRESS", "").strip()
    if scorer_address:
        rows.append({
            "name": "SignalPilot Opportunity Scorer",
            "role": "Standalone opportunity scoring",
            "address": scorer_address,
            "origin": "external",
            "description": "Address supplied for future Agentverse/ACP connection; not called by this API yet.",
        })
    return {"agents": rows}


@app.get("/api/marketplace-slots")
async def marketplace_slots() -> dict[str, Any]:
    slots = adapters.slot_status()
    return {"configured": sum(bool(s.get("name") and s.get("endpoint_or_address")) for s in slots), "total": len(slots), "slots": slots}


@app.post("/api/runs")
async def create_run(request: RunRequest) -> dict[str, Any]:
    profile = _profile(request)
    try:
        result = await run_demo(profile)
    except Exception as exc:
        audit.append("api", "run_error", details={"error_type": type(exc).__name__, "mode": request.mode})
        raise HTTPException(status_code=500, detail="Workflow run failed") from exc
    return {
        "run_id": result["run_id"],
        "mode": request.mode,
        "data_label": result["data_label"],
        "agents": [{"name": a.name, "address": a.address, "origin": "original"} for a in result["agents"].values()],
        "signals": [item.dict() for item in result["signals"]],
        "opportunities": [item.dict() for item in result["opportunities"]],
        "drafts": [{"status": "PENDING", **item.dict()} for item in result["drafts"]],
        "trace": result["trace"],
        "adapters": result["adapters"],
    }


@app.post("/api/compare")
async def compare_runs(request: RunRequest) -> dict[str, Any]:
    baseline = await run_demo(_profile(request, "baseline"))
    enhanced = await run_demo(_profile(request, "enhanced"))
    baseline_by_id = {item.opportunity_id: item for item in baseline["opportunities"]}
    diff = []
    for opportunity in enhanced["opportunities"]:
        previous = baseline_by_id.get(opportunity.opportunity_id)
        before = previous.fit_score if previous else 0
        before_evidence = {e.evidence_id for e in previous.evidence} if previous else set()
        added = [e.dict() for e in opportunity.evidence if e.evidence_id not in before_evidence]
        diff.append({
            "opportunity_id": opportunity.opportunity_id,
            "company": opportunity.company,
            "baseline_score": before,
            "enhanced_score": opportunity.fit_score,
            "score_delta": opportunity.fit_score - before,
            "new_evidence": added,
            "creator_credits": sorted({e.creator_credit for e in opportunity.evidence if e.creator_credit}),
        })
    return {
        "comparison_id": f"{baseline['run_id']}:{enhanced['run_id']}",
        "baseline_run_id": baseline["run_id"],
        "enhanced_run_id": enhanced["run_id"],
        "adapter_statuses": enhanced["adapters"],
        "diff": diff,
    }


@app.get("/api/runs")
async def list_runs() -> dict[str, Any]:
    return {"runs": store.list_runs()}


@app.get("/api/runs/{run_id}")
async def get_run(run_id: str) -> dict[str, Any]:
    result = store.get_run(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return result


@app.get("/api/runs/{run_id}/trace")
async def get_trace(run_id: str) -> dict[str, Any]:
    result = store.get_run(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return {"run_id": run_id, "trace": result["trace"]}


@app.post("/api/opportunities/{opportunity_id}/decision")
async def decide(opportunity_id: str, request: DecisionRequest) -> dict[str, Any]:
    draft = store.get_draft(opportunity_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Opportunity draft not found")
    store.set_draft_status(opportunity_id, request.decision)
    audit.append(request.actor, request.decision, opportunity_id=opportunity_id, note=request.note)
    return {"opportunity_id": opportunity_id, "status": request.decision}


@app.get("/api/audit")
async def get_audit(limit: int = 100) -> dict[str, Any]:
    return {"events": _audit_rows(max(1, min(limit, 500)))}


# In the container deployment the built React app is served by this same
# process, keeping the dashboard and API on one HTTPS origin. Local Vite
# development remains separate and uses its /api proxy.
frontend_dist = ROOT / "frontend" / "dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
