from __future__ import annotations

import asyncio
import json
import os
import secrets
import socket
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from uagents import Agent, Bureau, Context
from uagents.resolver import RulesBasedResolver

from src.adapters.registry import AdapterRegistry
from src.agents.researcher_agent import score_opportunity
from src.agents.scout_agent import demo_signals
from src.agents.strategist_agent import draft_outreach
from src.audit.logger import AuditLogger
from src.persistence.store import Store
from src.schemas.models import (
    BusinessProfile,
    ResearchToStrategist,
    ScoutToResearcher,
    TraceEvent,
    EvidenceItem,
    WorkflowComplete,
)

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
_LOCAL_SEEDS: dict[str, str] = {}


class _LocalWorkflowAgent(Agent):
    """Per-run workflow agent; it has no public Agentverse registration."""

    async def _update_agent_status(self, active: bool) -> None:
        # These agents exist only for one API request and have no public
        # Almanac endpoint. Avoid blocking startup/shutdown on status updates
        # for agents that were never registered.
        return None


def _seed(name: str) -> str:
    configured = os.getenv(name)
    if configured:
        return configured
    if name not in _LOCAL_SEEDS:
        _LOCAL_SEEDS[name] = secrets.token_hex(32)
        print(f"DEMO: {name} missing; generated an ephemeral local identity for this process.")
    return _LOCAL_SEEDS[name]


def _free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def build_agents(
    profile: BusinessProfile,
    *,
    loop: asyncio.AbstractEventLoop | None = None,
    run_id: str | None = None,
    store: Store | None = None,
    audit: AuditLogger | None = None,
    adapter_registry: AdapterRegistry | None = None,
    signals_override: list[Any] | None = None,
    data_label: str = "LOCAL_SEED_DATA",
) -> tuple[Bureau, dict[str, Agent], asyncio.Event, dict[str, Any]]:
    """Create three distinct uAgents connected by typed, real uAgents messages."""
    run_id = run_id or str(uuid.uuid4())
    store = store or Store(ROOT / "data" / "signalpilot.sqlite")
    audit = audit or AuditLogger(ROOT / "data" / "audit.jsonl")
    adapter_registry = adapter_registry or AdapterRegistry(ROOT / "config" / "marketplace_slots.json")
    adapter_registry.begin_run()
    if loop is None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # Preserve synchronous construction support for identity-only callers.
            loop = None
    # This workflow is intentionally self-contained: the three agents live
    # inside the same API process, so route their signed messages directly to
    # the local Bureau receiver instead of depending on public Almanac records.
    bureau_port = _free_port()
    local_submit_endpoint = f"http://127.0.0.1:{bureau_port}/submit"
    agents = {
        "scout": _LocalWorkflowAgent(name="signal-scout", seed=_seed("SCOUT_SEED"), loop=loop),
        "researcher": _LocalWorkflowAgent(name="account-researcher", seed=_seed("RESEARCHER_SEED"), loop=loop),
        "strategist": _LocalWorkflowAgent(name="outreach-strategist", seed=_seed("STRATEGIST_SEED"), loop=loop),
    }
    if len({agent.address for agent in agents.values()}) != 3:
        raise ValueError("Agent seeds must resolve to three distinct uAgent addresses.")
    for agent in agents.values():
        agent._resolver = RulesBasedResolver(
            {
                peer.address: local_submit_endpoint
                for peer in agents.values()
                if peer.address != agent.address
            }
        )

    state: dict[str, Any] = {
        "seq": 0,
        "sent_at": {},
        "signals": [],
        "opportunities": [],
        "drafts": [],
        "adapters": [],
        "data_label": data_label,
        "complete": asyncio.Event(),
        "started": asyncio.Event(),
        "startup_count": 0,
    }

    def trace(sender_key: str, recipient_key: str, model: Any, payload: Any, latency: float = 0) -> None:
        state["seq"] += 1
        event = TraceEvent(
            run_id=run_id,
            seq=state["seq"],
            timestamp=datetime.now(timezone.utc).isoformat(),
            sender_name=agents[sender_key].name,
            sender_address=agents[sender_key].address,
            recipient_name=agents[recipient_key].name,
            recipient_address=agents[recipient_key].address,
            message_type=model.__name__,
            latency_ms=latency,
            status="OK",
            origin="Original",
            payload_summary=(
                f"{len(payload.signals)} signals"
                if hasattr(payload, "signals")
                else f"{len(payload.opportunities)} opportunities"
                if hasattr(payload, "opportunities")
                else f"{len(payload.drafts)} drafts"
            ),
        )
        store.save_trace(event)
        audit.append(
            "agent",
            "message_exchange",
            details={"run_id": run_id, "seq": event.seq, "message_type": event.message_type, "status": event.status},
        )
        print(f"DEMO: A2A {event.seq}: {event.sender_name} -> {event.recipient_name} [{event.message_type}] {event.payload_summary}")

    @agents["scout"].on_event("startup")
    async def scout_started(ctx: Context) -> None:
        state["startup_count"] += 1
        if state["startup_count"] == 3:
            state["started"].set()

    @agents["researcher"].on_event("startup")
    async def researcher_started(ctx: Context) -> None:
        state["startup_count"] += 1
        if state["startup_count"] == 3:
            state["started"].set()

    @agents["strategist"].on_event("startup")
    async def strategist_started(ctx: Context) -> None:
        state["startup_count"] += 1
        if state["startup_count"] == 3:
            state["started"].set()

    @agents["scout"].on_interval(period=0.5)
    async def start_workflow(ctx: Context) -> None:
        if state["signals"] or state["complete"].is_set():
            return
        signals = signals_override if signals_override is not None else demo_signals(profile)
        state["signals"] = signals
        state["sent_at"]["scout"] = time.perf_counter()
        message = ScoutToResearcher(run_id=run_id, profile=profile, signals=signals, data_label=data_label)
        await ctx.send(agents["researcher"].address, message)
        trace("scout", "researcher", ScoutToResearcher, message)

    # This endpoint runs a finite workflow once. Keep the interval registration
    # for standalone Bureau use, while exposing the same agent callback for the
    # request runner to trigger after every startup hook has completed.
    state["dispatch_workflow"] = start_workflow

    @agents["researcher"].on_message(model=ScoutToResearcher)
    async def research(ctx: Context, sender: str, message: ScoutToResearcher) -> None:
        if sender != agents["scout"].address:
            audit.append("agent", "rejected_unexpected_sender", details={"run_id": run_id, "agent": "researcher"})
            return
        started = state["sent_at"].get("scout", time.perf_counter())
        opportunities = [score_opportunity(message.profile, signal) for signal in message.signals]
        if message.profile.mode == "enhanced":
            for opportunity in opportunities:
                result = await adapter_registry.invoke(
                    "enrichment",
                    {"company": opportunity.company, "fields": ["industry", "employee_count", "funding", "location", "website"]},
                )
                provider = os.getenv("GLASSER_PROVIDER", "")
                endpoint = os.getenv("GLASSER_ENDPOINT", "")
                call = {
                    "slot": "enrichment",
                    "provider": provider,
                    "endpoint": endpoint,
                    "status": result.status,
                    "latency_ms": result.latency_ms,
                    "cost_usd": result.data.get("cost_usd"),
                    "error": result.error,
                }
                state["adapters"].append(call)
                audit.append(
                    "adapter",
                    "invoke",
                    details={"run_id": run_id, **call},
                )
                state["seq"] += 1
                adapter_event = TraceEvent(
                    run_id=run_id,
                    seq=state["seq"],
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    sender_name="Glasser",
                    sender_address="",
                    recipient_name=agents["researcher"].name,
                    recipient_address=agents["researcher"].address,
                    message_type="CompanyEnrichment",
                    latency_ms=result.latency_ms,
                    status=result.status,
                    origin="Marketplace: Glasser",
                    payload_summary=f"{opportunity.company}; endpoint={endpoint or 'unconfigured'}; cost_usd={result.data.get('cost_usd') or 'unknown'}",
                )
                store.save_trace(adapter_event)
                if result.status in {"OK", "CACHED"}:
                    enriched = result.data.get("result", {})
                    opportunity.evidence.append(
                        EvidenceItem(
                            evidence_id=f"ev-glasser-{opportunity.opportunity_id}",
                            claim=f"Glasser enrichment response: {json.dumps(enriched, sort_keys=True)[:700]}",
                            source_url=result.data.get("run_url", "https://app.glasser.ai/"),
                            origin="marketplace:Glasser",
                            creator_credit="Glasser",
                        )
                    )
                    opportunity.gaps_or_risks.append("Review Glasser enrichment output and source before relying on it.")
        state["opportunities"] = opportunities
        for opportunity in opportunities:
            store.save_opportunity(run_id, opportunity)
        reply = ResearchToStrategist(
            run_id=run_id,
            profile=message.profile,
            opportunities=opportunities,
            data_label=message.data_label,
        )
        state["sent_at"]["researcher"] = time.perf_counter()
        await ctx.send(agents["strategist"].address, reply)
        trace("researcher", "strategist", ResearchToStrategist, reply, (state["sent_at"]["researcher"] - started) * 1000)

    @agents["strategist"].on_message(model=ResearchToStrategist)
    async def strategize(ctx: Context, sender: str, message: ResearchToStrategist) -> None:
        if sender != agents["researcher"].address:
            audit.append("agent", "rejected_unexpected_sender", details={"run_id": run_id, "agent": "strategist"})
            return
        drafts = [draft_outreach(opportunity) for opportunity in message.opportunities]
        state["drafts"] = drafts
        for draft in drafts:
            store.save_draft(run_id, draft)
        final = WorkflowComplete(run_id=run_id, drafts=drafts, data_label=message.data_label)
        await ctx.send(agents["scout"].address, final)
        trace("strategist", "scout", WorkflowComplete, final)

    @agents["scout"].on_message(model=WorkflowComplete)
    async def workflow_complete(ctx: Context, sender: str, message: WorkflowComplete) -> None:
        if sender != agents["strategist"].address:
            return
        state["drafts"] = message.drafts
        state["complete"].set()

    bureau = Bureau(agents=list(agents.values()), port=bureau_port, loop=loop)
    store.save_run(run_id, profile.mode, data_label, datetime.now(timezone.utc).isoformat())
    audit.append("orchestrator", "run_started", details={"run_id": run_id, "mode": profile.mode})
    return bureau, agents, state["complete"], state


async def run_demo(
    profile: BusinessProfile | None = None,
    timeout: float = 20,
    *,
    signals_override: list[Any] | None = None,
    data_label: str = "LOCAL_SEED_DATA",
) -> dict[str, Any]:
    profile = profile or BusinessProfile()
    run_id = str(uuid.uuid4())
    store = Store(ROOT / "data" / "signalpilot.sqlite")
    audit = AuditLogger(ROOT / "data" / "audit.jsonl")
    bureau, agents, complete, state = build_agents(
        profile,
        loop=asyncio.get_running_loop(),
        run_id=run_id,
        store=store,
        audit=audit,
        signals_override=signals_override,
        data_label=data_label,
    )
    if data_label == "LOCAL_SEED_DATA":
        print("DEMO: LOCAL_SEED_DATA - no live web or marketplace calls are being made.")
    else:
        print(f"DEMO: {data_label} - user-provided signal; no external verification performed.")
    for agent in agents.values():
        print(f"DEMO: {agent.name} address: {agent.address}")
    # The normal Bureau.run_async() owns the whole event loop and has a broad
    # task-cancellation sweep. For this finite local smoke workflow, start the
    # Bureau-managed ASGI receiver and each real Agent explicitly so shutdown
    # can be scoped to known agent tasks instead of cancelling unrelated loop
    # tasks.
    for agent in agents.values():
        agent.setup()
    server_task = asyncio.create_task(bureau._server.serve())
    try:
        await asyncio.wait_for(state["started"].wait(), timeout=min(timeout, 10))
        await state["dispatch_workflow"](agents["scout"]._build_context())
        await asyncio.wait_for(complete.wait(), timeout=timeout)
    finally:
        server = getattr(bureau._server, "_server", None)
        if server is not None:
            server.should_exit = True
            server.force_exit = True
        await asyncio.wait_for(server_task, timeout=8)
        pending = []
        for agent in agents.values():
            pending.extend(agent._interval_tasks)
            pending.extend(agent._message_tasks)
            pending.extend(agent._rest_tasks)
            pending.extend(
                task
                for task in (agent._registration_task, agent._message_queue_task, agent._dispenser_task)
                if task is not None
            )
        for task in pending:
            if not task.done():
                task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        for agent in agents.values():
            await agent.run_shutdown_tasks()
    audit.append("orchestrator", "run_completed", details={"run_id": run_id, "messages": state["seq"]})
    return {"run_id": run_id, "agents": agents, **state, "trace": store.fetch_trace(run_id)}
