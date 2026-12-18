import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.orchestration import run_demo
from src.schemas.models import BusinessProfile


async def main() -> int:
    result = await run_demo(BusinessProfile())
    addresses = [agent.address for agent in result["agents"].values()]
    if len(addresses) != 3 or len(set(addresses)) != 3:
        raise RuntimeError("Smoke test failed: expected three distinct uAgent addresses.")
    if result["seq"] < 3 or not result["drafts"]:
        raise RuntimeError("Smoke test failed: structured A2A handoffs did not complete.")
    for opportunity in result["opportunities"]:
        print(f"DEMO: OPPORTUNITY {opportunity.company}: fit={opportunity.fit_score}/100")
        print("DEMO: SCORE " + json.dumps([factor.dict() for factor in opportunity.score_breakdown]))
    for draft in result["drafts"]:
        print(f"DEMO: OUTREACH {draft.opportunity_id}: {draft.subject}")
        print(f"DEMO: CITATIONS {json.dumps([citation.dict() for citation in draft.citations])}")
    print("DEMO: ADAPTER STATUS " + json.dumps(result["adapters"]))
    print(f"DEMO: PASS run_id={result['run_id']} messages={result['seq']} distinct_agents=3")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
