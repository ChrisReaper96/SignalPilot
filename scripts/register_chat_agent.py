"""Register the local Chat Protocol agent with Agentverse using its API key."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from uagents_core.utils.registration import RegistrationRequestCredentials, register_chat_agent

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

api_key = os.environ.get("AGENTVERSE_API_KEY")
seed = os.environ.get("SIGNALPILOT_CHAT_SEED")
if not api_key or not seed:
    raise RuntimeError("Set AGENTVERSE_API_KEY and SIGNALPILOT_CHAT_SEED in the private .env first.")

register_chat_agent(
    "SignalPilot Workflow Agent",
    os.environ.get("SIGNALPILOT_CHAT_ENDPOINT", "http://127.0.0.1:8004/submit"),
    active=True,
    credentials=RegistrationRequestCredentials(
        agentverse_api_key=api_key,
        agent_seed_phrase=seed,
    ),
)
print("Registration request completed. Check the agent profile in Agentverse and keep the mailbox agent running.")
