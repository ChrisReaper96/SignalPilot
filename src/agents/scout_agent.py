from datetime import datetime, timezone

from src.schemas.models import BusinessProfile, SignalItem


def demo_signals(profile: BusinessProfile) -> list[SignalItem]:
    """Deterministic fixtures, explicitly labeled as local seed data."""
    today = datetime.now(timezone.utc).date().isoformat()
    seeds = [
        ("northstar", "Northstar Labs", "security hiring", "DEMO: Northstar Labs is expanding its security engineering team.", 0.86),
        ("harbor", "HarborPay", "funding", "DEMO: HarborPay recently announced a Series A funding round.", 0.82),
        ("ledgerleaf", "Ledgerleaf", "compliance hiring", "DEMO: Ledgerleaf posted a new compliance operations role.", 0.78),
    ]
    return [
        SignalItem(
            signal_id=signal_id,
            company=company,
            signal_type=signal_type,
            summary=summary,
            source_url=f"local://seed-data/{signal_id}",
            source_type="LOCAL_SEED_DATA",
            timestamp=today,
            confidence=confidence,
            origin="original",
        )
        for signal_id, company, signal_type, summary, confidence in seeds
        if signal_type in profile.signal_types or not profile.signal_types
    ]
