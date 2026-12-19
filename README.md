![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

# SignalPilot — Phase 1–3 backend

SignalPilot turns public business signals into researched opportunities and human-reviewed outreach drafts. This scaffold focuses on three distinct Fetch.ai `uAgents` exchanging typed messages in a local, deterministic demo.

## Current scope

- Signal Scout, Account Researcher, and Outreach Strategist are separate `uAgents` with identities derived from unique seeds.
- The local workflow uses Fetch.ai's `Bureau` and structured `uagents.Model` messages.
- Demo records are labeled `DEMO:` and `LOCAL_SEED_DATA`; no live research or marketplace purchase is claimed.
- Marketplace slots are placeholders. Glasser calls use its official CLI only after a provider/endpoint is explicitly configured and enabled.
- `ui-reference/` is kept separate and is not modified by this backend scaffold.
- FastAPI exposes health, agent, slot, run, compare, trace, and approval endpoints.

## Standalone Opportunity Scorer address

The project owner provided this Fetch.ai agent address for the separately hosted atomic Opportunity Scorer:

`agent1qt5d0vqr9gut7ytks8h582unhl9jvucg2xz456t7l2zf2k8ylhat2uu9dfj`

This address is recorded for future Agentverse/ACP connection work. The scorer is not yet called by this local workflow, and the address has not been independently verified here.

## ASI:One workflow chat agent

`signalpilot_chat_agent.py` is the mailbox-enabled ASI:One front door. It accepts a user-provided company signal, runs the existing three-agent Scout → Researcher → Strategist workflow, and returns the score, evidence, draft, and trace in chat. User-provided signals are labeled `USER_SUPPLIED_INPUT` and are not independently verified. Scoring and outreach functions are deterministic project code; no outreach is sent. See [SIGNALPILOT_CHAT_README.md](SIGNALPILOT_CHAT_README.md) for a sample chat prompt and run instructions.

Set a stable private `SIGNALPILOT_CHAT_SEED` and `ASI1_API_KEY` in `.env` before starting the chat agent. Keep it running while using ASI:One. Copy the generated public `agent1...` address from its startup log into the README before publication; never publish the seed.

Registered SignalPilot Workflow Agent address: `agent1q09kma37snkrd40uka0wdm59ycsw63gr2pm5r855u76fj0j8paa86e0vrca`.

## Setup

```powershell
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
Copy-Item .env.example .env
```

Leave the optional seeds empty for ephemeral local identities. Set distinct stable seeds in your private `.env` only when you need the same addresses across restarts. Never commit `.env`.

To keep the three local agent addresses stable, set unique `SCOUT_SEED`, `RESEARCHER_SEED`, and `STRATEGIST_SEED` values in `.env`. The optional externally hosted Opportunity Scorer address is recorded below.

Glasser remains disabled by default. Review provider/endpoint pricing in Glasser before configuring `GLASSER_PROVIDER` and `GLASSER_ENDPOINT`; then set `GLASSER_API_KEY` in `.env` and explicitly set `GLASSER_ENABLED=true`. Successful responses are cached in ignored `data/glasser_cache.json`. This code never makes Glasser calls during tests.

## Run and verify

```powershell
.venv\Scripts\python.exe scripts\smoke_test.py
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m uvicorn src.api:app --reload
```

FastAPI listens at `http://127.0.0.1:8000`. Useful routes: `/api/health`, `/api/agents`, `/api/marketplace-slots`, `/api/runs`, `/api/compare`, and `/api/audit`.

## React dashboard

The Vite application lives in `frontend/`. Start the API in one terminal and then run the frontend from a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server proxies `/api` to `http://127.0.0.1:8000`. For a deployed API, set `VITE_API_BASE_URL` in the frontend environment. To produce the static production bundle, run `npm run build` from `frontend/`. Keep `frontend/node_modules/` and `frontend/dist/` out of Git; commit `frontend/package-lock.json` for reproducible installs.

The smoke test exits successfully only after three distinct real uAgent identities have exchanged the three structured handoffs and the workflow produced scored opportunities and citation-linked drafts. It prints generated addresses and writes local SQLite/JSONL files under `data/`, which Git ignores.

## Public demo deployment

The root `Dockerfile` builds the React dashboard and serves it with FastAPI on one origin. `render.yaml` is a free Render Blueprint for a judge demo. Push this repository/branch to GitHub, then in Render choose **New → Blueprint**, connect `ChrisReaper96/SignalPilot`, select the branch containing these deployment files, and approve the `signalpilot-demo` service. Render will provide the public HTTPS URL; verify `/api/health` and the root page after the first deploy. Do not add `.env` or API keys to Render for this fixture-only demo.

The free service sleeps after inactivity and its local SQLite/audit files are ephemeral, so it may take a short time to wake and demo decisions/logs can reset after a restart. SignalPilot currently uses labeled `LOCAL_SEED_DATA`; the dashboard is public, but live research and marketplace adapters are not configured. The ASI:One mailbox chat agent is a separate process and must remain connected to Agentverse independently of this web deployment.

## Architecture

```text
Signal Scout --ScoutToResearcher--> Account Researcher
     ^                                     |
     |                                     | ResearchToStrategist
     +------WorkflowComplete---------------v
                                 Outreach Strategist
```

## Secrets and data

Copy `.env.example` to `.env` and add credentials locally. The Glasser key is loaded from this local file and excluded from logs and Git. External content must pass through `wrap_untrusted_text` before any future model prompt.

## Current limitations

- The API workflow uses local fixtures only (`LOCAL_SEED_DATA`) and has no live web search, Glasser call, or external marketplace capability. The optional ASI:One chat front door uses the ASI:One model only to extract user-provided request fields.
- All marketplace slots start as `NOT_CONFIGURED`.
- Glasser provider/endpoint selection remains unconfigured pending current catalog and pricing review. No live Glasser call has been made.
- Chat-agent registration and ASI:One runtime verification still require the owner to configure credentials, run the mailbox agent, and complete/check Agentverse registration.
- Outreach drafts require human review; this scaffold does not send email.
