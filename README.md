# SignalPilot — Phase 1 and 2

SignalPilot turns public business signals into researched opportunities and human-reviewed outreach drafts. This scaffold focuses on three distinct Fetch.ai `uAgents` exchanging typed messages in a local, deterministic demo.

## Current scope

- Signal Scout, Account Researcher, and Outreach Strategist are separate `uAgents` with identities derived from unique seeds.
- The local workflow uses Fetch.ai's `Bureau` and structured `uagents.Model` messages.
- Demo records are labeled `DEMO:` and `LOCAL_SEED_DATA`; no live research or marketplace purchase is claimed.
- Marketplace slots are placeholders. Glasser is only an honest adapter hook until its API contract and credentials are configured.
- `ui-reference/` is kept separate and is not modified by this backend scaffold.

## Standalone Opportunity Scorer address

The project owner provided this Fetch.ai agent address for the separately hosted atomic Opportunity Scorer:

`agent1qt5d0vqr9gut7ytks8h582unhl9jvucg2xz456t7l2zf2k8ylhat2uu9dfj`

This address is recorded for future Agentverse/ACP connection work. The scorer is not yet called by this local workflow, and the address has not been independently verified here.

## Setup

```powershell
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
Copy-Item .env.example .env
```

Leave the optional seeds empty for ephemeral local identities. Set distinct stable seeds in your private `.env` only when you need the same addresses across restarts. Never commit `.env`.

## Run and verify

```powershell
.venv\Scripts\python.exe scripts\smoke_test.py
.venv\Scripts\python.exe -m pytest
```

The smoke test exits successfully only after three distinct real uAgent identities have exchanged the three structured handoffs and the workflow produced scored opportunities and citation-linked drafts. It prints generated addresses and writes local SQLite/JSONL files under `data/`, which Git ignores.

## Architecture

```text
Signal Scout --ScoutToResearcher--> Account Researcher
     ^                                     |
     |                                     | ResearchToStrategist
     +------WorkflowComplete---------------v
                                 Outreach Strategist
```

## Secrets and data

Copy `.env.example` to `.env` and add credentials locally. Secrets are read from environment variables and are excluded from logs and Git. External content must pass through `wrap_untrusted_text` before any future model prompt.

## Current limitations

- Local fixtures only (`LOCAL_SEED_DATA`); no live web search, LLM, Glasser API call, or external marketplace capability is wired.
- All marketplace slots start as `NOT_CONFIGURED`.
- Agentverse registration, Finch/BAND integrations, public hosting, FastAPI, and UI wiring are out of scope for this phase.
- Outreach drafts require human review; this scaffold does not send email.
