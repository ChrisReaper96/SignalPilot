from __future__ import annotations

from typing import Literal

from pydantic.v1 import Field
from uagents import Model


class BusinessProfile(Model):
    offer: str = Field(default="SOC 2 compliance automation")
    ideal_customer: str = Field(
        default="US fintechs that recently raised Seed/Series A or are hiring security/compliance roles"
    )
    geography: str = Field(default="United States")
    signal_types: list[str] = Field(
        default_factory=lambda: ["funding", "security hiring", "compliance hiring"]
    )
    mode: Literal["baseline", "enhanced"] = "baseline"


class SignalItem(Model):
    signal_id: str
    company: str
    signal_type: str
    summary: str
    source_url: str
    source_type: str
    timestamp: str
    confidence: float = Field(ge=0, le=1)
    origin: str = "original"


class EvidenceItem(Model):
    evidence_id: str
    claim: str
    source_url: str
    origin: str = "original"
    creator_credit: str = ""


class ScoreFactor(Model):
    name: str
    points: int = Field(ge=0, le=100)
    reasoning: str


class OpportunityBrief(Model):
    opportunity_id: str
    company: str
    fit_score: int = Field(ge=0, le=100)
    score_breakdown: list[ScoreFactor]
    evidence: list[EvidenceItem]
    gaps_or_risks: list[str]
    recommended_next_action: str


class ClaimCitation(Model):
    claim: str
    evidence_id: str
    creator_credit: str = ""


class OutreachDraft(Model):
    opportunity_id: str
    channel: str
    subject: str
    body: str
    recommended_next_action: str
    citations: list[ClaimCitation]


class TraceEvent(Model):
    run_id: str
    seq: int
    timestamp: str
    sender_name: str
    sender_address: str
    recipient_name: str
    recipient_address: str
    message_type: str
    latency_ms: float = 0
    status: str = "OK"
    origin: str = "Original"
    payload_summary: str


class ScoutToResearcher(Model):
    run_id: str
    profile: BusinessProfile
    signals: list[SignalItem]
    data_label: str = "LOCAL_SEED_DATA"


class ResearchToStrategist(Model):
    run_id: str
    profile: BusinessProfile
    opportunities: list[OpportunityBrief]
    data_label: str = "LOCAL_SEED_DATA"


class WorkflowComplete(Model):
    run_id: str
    drafts: list[OutreachDraft]
    data_label: str = "LOCAL_SEED_DATA"
