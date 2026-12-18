from src.schemas.models import (
    BusinessProfile,
    EvidenceItem,
    OpportunityBrief,
    ScoreFactor,
    SignalItem,
)


def score_opportunity(
    profile: BusinessProfile, signal: SignalItem
) -> OpportunityBrief:
    """Reusable deterministic scoring function; outputs explain every factor."""
    profile_text = f"{profile.offer} {profile.ideal_customer}".lower()
    signal_text = f"{signal.signal_type} {signal.summary}".lower()
    alignment = 35 if any(term in signal_text for term in ("security", "compliance", "funding")) else 20
    growth = 25 if "series a" in signal_text or "funding" in signal_text else 15
    evidence_points = round(signal.confidence * 25)
    geography = 15 if "us" in profile.geography.lower() else 10
    factors = [
        ScoreFactor(name="Offer alignment", points=alignment, reasoning=f"Signal is compared with the offer and ICP: {profile_text[:90]}"),
        ScoreFactor(name="Buying momentum", points=growth, reasoning="Funding or relevant hiring can indicate a near-term evaluation window."),
        ScoreFactor(name="Evidence confidence", points=evidence_points, reasoning=f"Signal confidence is {signal.confidence:.2f}; source is labeled {signal.source_type}."),
        ScoreFactor(name="Geography", points=geography, reasoning=f"Target geography is {profile.geography}.")
    ]
    total = min(100, sum(item.points for item in factors))
    evidence = [
        EvidenceItem(
            evidence_id=f"ev-{signal.signal_id}",
            claim=signal.summary,
            source_url=signal.source_url,
            origin=signal.origin,
        )
    ]
    return OpportunityBrief(
        opportunity_id=f"opp-{signal.signal_id}",
        company=signal.company,
        fit_score=total,
        score_breakdown=factors,
        evidence=evidence,
        gaps_or_risks=["Local fixture only; verify the signal from a primary source before outreach."],
        recommended_next_action="Verify the hiring or funding signal, then review the draft before contact.",
    )
