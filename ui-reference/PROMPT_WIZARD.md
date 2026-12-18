# Prompt Wizard preflight

Completed before source generation. The original request is the acceptance authority; the enhancement only adds clarity and cannot remove source requirements.

Model: claude-sonnet-4-6

## Original request (verbatim)

Build SignalPilot from the project brief I’m providing. First inspect the current repository and any attached strategy dossier; report what you find and identify the actual Python, Node, and dependency versions available. The repo may be empty.

This is a solo hackathon MVP. Optimize for a reliable, honest live demo. Do not build a marketplace, billing, authentication, or always-on crawling. Do not claim marketplace purchases or integrations that have not happened.

For this first build, implement Phase 1 and Phase 2 only from the brief:
1. Create the minimal project structure, structured schemas, configuration, local persistence, and append-only audit logging.
2. Implement three distinct Fetch.ai uAgents with their own identities and addresses: Signal Scout, Account Researcher, and Outreach Strategist.
3. Implement and run a CLI smoke test that sends structured messages through the real agent-to-agent workflow and prints the addresses, messages, and outputs.
4. If no external AI or search credentials are configured, use clearly labeled deterministic local demo data. Never label fixtures as live research.
Before coding, show me the short file tree and confirm the proposed stack fits this environment. Then build Phase 1 and Phase 2, run the smoke test, and report the exact command, actual output, files changed, and limitations. Do not start the marketplace adapters or dashboard yet. Do not create or expose secrets. Ask me only if a decision or credential is truly blocking.
also Use https://github.com/ChrisReaper96/SignalPilot.git as the project repository. Inspect the repository before making changes, preserve any existing work, and commit only project files. Keep .env, API keys, credentials, personal information, and local-only data out of Git; add or update .gitignore and provide .env.example with placeholder values. Show me the changed-file list and commit before pushing changes to the repository.

## Additive Wizard enhancement

Key Requirements:
Preserve every explicit requirement and acceptance check from the source prompt while creating the required application from scratch. Build Phase 1 and Phase 2 only. Do not build a marketplace, billing, authentication, or always-on crawling. Do not claim marketplace purchases or integrations that have not happened. Never label fixture data as live research; prefix all demo output with DEMO:.
Goal:
Build the SignalPilot hackathon MVP against the GitHub repo ChrisReaper96/SignalPilot, implementing Phase 1 project scaffolding and Phase 2 three-agent workflow with a passing CLI smoke test.
Execute these tasks exactly:
1. INSPECT FIRST: Clone or inspect https://github.com/ChrisReaper96/SignalPilot.git, report every existing file, then report the actual Python version, pip version, and whether the fetchai or uagents package is installable in this environment. Do not write any code until this report is confirmed.
2. PHASE 1: Create the minimal file tree including src/agents/, src/schemas/, src/persistence/, src/audit/, config/, tests/, .env.example, .gitignore, and README.md. Implement Pydantic structured schemas, a JSON or SQLite local persistence layer, and an append-only audit log that timestamps every agent event.
3. PHASE 2: Implement three uAgents each with a unique identity and address: SignalScout, AccountResearcher, and OutreachStrategist. Wire structured message passing between them. If no external credentials are present, fall back to deterministic local demo data and prefix every printed output line with DEMO:.
4. SMOKE TEST: Implement and run python smoke_test.py, printing each agent address, each message sent, and each output. The test must exit 0 with no exceptions to pass.
5. GIT SAFETY: Ensure .gitignore covers .env, venv/, __pycache__/, *.pyc, *.sqlite, and any secrets. Commit only project files with message format feat: Phase 1 and 2 scaffold and agents. Show the changed-file list before pushing to the repository.

## Planned changes

1. **medium** Clarify the inspect-then-report gate so the agent explicitly pauses after repo/environment inspection before writing any code, preventing wasted work on wrong Python/Node versions.
2. **medium** Specify exact deliverables for Phase 1 (file tree, schemas, config, local persistence with JSON or SQLite, append-only audit log) and Phase 2 (three uAgents with distinct identities, message protocols, and a synchronous CLI smoke test) with explicit acceptance checks.
3. **high** Reinforce git safety rules: .gitignore must cover .env, __pycache__, *.pyc, venv/, and any credential files; .env.example must ship with every secret replaced by a placeholder; commit message format specified.
4. **medium** Add a demo-data labeling rule requiring any fixture or deterministic fallback to be prefixed with DEMO: in all printed output so a live demo audience cannot mistake it for live data.
