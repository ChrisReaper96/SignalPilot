from src.schemas.models import ClaimCitation, OpportunityBrief, OutreachDraft


def draft_outreach(opportunity: OpportunityBrief) -> OutreachDraft:
    evidence = opportunity.evidence[0]
    claim = evidence.claim
    return OutreachDraft(
        opportunity_id=opportunity.opportunity_id,
        channel="email",
        subject=f"A thought on {opportunity.company}'s security growth",
        body=(
            f"Hi {opportunity.company} team,\n\n"
            f"{claim} If you're evaluating ways to streamline SOC 2 work, "
            "I can share a short overview of how our automation supports security teams.\n\n"
            "Would a brief conversation be useful?"
        ),
        recommended_next_action=opportunity.recommended_next_action,
        citations=[
            ClaimCitation(
                claim=claim,
                evidence_id=evidence.evidence_id,
                creator_credit=evidence.creator_credit,
            )
        ],
    )
