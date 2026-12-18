import React, { useMemo, useState } from 'react'
import './App.css'

const agents = [
  { name: 'Signal Scout', role: 'Finds buying signals', address: 'agent1qv8signalpilot-scout-demo' },
  { name: 'Account Researcher', role: 'Builds account context', address: 'agent1qv8signalpilot-research-demo' },
  { name: 'Outreach Strategist', role: 'Shapes a relevant next step', address: 'agent1qv8signalpilot-outreach-demo' },
]

const demoRun = [
  { from: 'Signal Scout', to: 'Account Researcher', message: 'signal.detected: hiring surge at Northstar Labs', output: 'High-intent signal recorded (local demo data)' },
  { from: 'Account Researcher', to: 'Outreach Strategist', message: 'account.context: 42-person B2B SaaS team, Series A', output: 'Research brief assembled (local demo data)' },
  { from: 'Outreach Strategist', to: 'CLI', message: 'outreach.proposal: lead with engineering capacity angle', output: 'Three-touch sequence drafted (local demo data)' },
]

function App() {
  const [running, setRunning] = useState(false)
  const [completed, setCompleted] = useState(false)
  const [target, setTarget] = useState('Northstar Labs')

  const status = useMemo(() => running ? 'Running smoke test' : completed ? 'Smoke test complete' : 'Ready for local demo', [running, completed])

  function runSmokeTest() {
    setRunning(true)
    setCompleted(false)
    window.setTimeout(() => {
      setRunning(false)
      setCompleted(true)
    }, 850)
  }

  return (
    <main className="shell">
      <header className="topbar">
        <div className="brand"><span className="brand-mark">S</span><span>SignalPilot</span></div>
        <span className="eyebrow">Phase 1–2 MVP</span>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <p className="kicker">Agent-to-agent prospecting, made inspectable</p>
          <h1>Signals in.<br /><em>Useful outreach out.</em></h1>
          <p className="lede">A reliable local demo of three Fetch.ai-inspired uAgents passing structured context through an append-only workflow.</p>
          <div className="hero-actions">
            <button className="primary" onClick={runSmokeTest} disabled={running}>{running ? 'Running…' : 'Run CLI smoke test'}</button>
            <span className="status-dot"><i /> {status}</span>
          </div>
        </div>
        <div className="hero-card">
          <div className="card-label">Current target</div>
          <label htmlFor="target">Account name</label>
          <input id="target" value={target} onChange={(event) => setTarget(event.target.value)} />
          <div className="metric-row"><strong>3</strong><span>distinct agent identities</span></div>
          <div className="metric-row"><strong>0</strong><span>external credentials required</span></div>
          <p className="sample-note">Local demo data · not live research</p>
        </div>
      </section>

      <section className="agents-section">
        <div className="section-heading"><div><p className="kicker">The workflow</p><h2>Three focused agents. One trace.</h2></div><span className="mono">/local/audit.log</span></div>
        <div className="agent-grid">
          {agents.map((agent, index) => <article className="agent-card" key={agent.name}>
            <div className="agent-number">0{index + 1}</div>
            <div className="agent-icon">{index === 0 ? '⌁' : index === 1 ? '◎' : '↗'}</div>
            <h3>{agent.name}</h3><p>{agent.role}</p>
            <code>{agent.address}</code>
          </article>)}
        </div>
      </section>

      <section className="trace-section">
        <div className="section-heading"><div><p className="kicker">Structured message trace</p><h2>{completed ? 'Smoke test output' : 'Ready to inspect the handoff'}</h2></div><span className="pill">{completed ? '3 messages logged' : 'awaiting run'}</span></div>
        <div className="trace-list">
          {demoRun.map((item, index) => <div className={`trace-row ${completed ? 'revealed' : ''}`} key={item.message}>
            <span className="trace-index">0{index + 1}</span><div className="trace-main"><div><strong>{item.from}</strong><span className="arrow">→</span><strong>{item.to}</strong></div><code>{item.message}</code></div><span className="trace-output">{completed ? item.output : 'queued'}</span>
          </div>)}
        </div>
      </section>

      <footer><span>SignalPilot / honest by design</span><span>Fixtures are labeled. Credentials stay local.</span></footer>
    </main>
  )
}

export default App
