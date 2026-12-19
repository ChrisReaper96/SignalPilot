import { useCallback, useEffect, useMemo, useState } from 'react'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
const DEFAULT_PROFILE = {
  offer: 'SOC 2 compliance automation',
  ideal_customer: 'US fintechs that recently raised Seed/Series A or are hiring security/compliance roles',
  geography: 'United States',
  signal_types: ['funding', 'security hiring', 'compliance hiring'],
}
const SIGNAL_OPTIONS = ['funding', 'security hiring', 'compliance hiring']

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.detail || `Request failed (${response.status})`)
  }
  return response.json()
}

function Badge({ children, tone = '' }) { return <span className={`badge ${tone}`}>{children || 'NOT_PROVIDED'}</span> }
function JsonError({ error, retry }) {
  if (!error) return null
  return <div className="error-box" role="alert"><span>{error}</span>{retry && <button className="button small" onClick={retry}>Retry</button>}</div>
}

function App() {
  const [health, setHealth] = useState(null)
  const [agents, setAgents] = useState([])
  const [slots, setSlots] = useState([])
  const [audit, setAudit] = useState([])
  const [profile, setProfile] = useState(DEFAULT_PROFILE)
  const [run, setRun] = useState(null)
  const [comparison, setComparison] = useState(null)
  const [trace, setTrace] = useState([])
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [decision, setDecision] = useState({})

  const loadOverview = useCallback(async () => {
    setError('')
    const results = await Promise.allSettled([
      request('/api/health'), request('/api/agents'), request('/api/marketplace-slots'), request('/api/audit?limit=20'),
    ])
    if (results[0].status === 'fulfilled') setHealth(results[0].value)
    if (results[1].status === 'fulfilled') setAgents(results[1].value.agents || [])
    if (results[2].status === 'fulfilled') setSlots(results[2].value.slots || [])
    if (results[3].status === 'fulfilled') setAudit(results[3].value.events || [])
    const failed = results.find((item) => item.status === 'rejected')
    if (failed) setError(failed.reason.message || 'Could not load all dashboard data.')
  }, [])

  useEffect(() => { loadOverview() }, [loadOverview])

  const updateProfile = (key, value) => setProfile((current) => ({ ...current, [key]: value }))
  const payload = (mode) => ({ business_profile: { ...profile, mode }, mode })

  async function startRun(mode) {
    setBusy(mode); setError(''); setComparison(null); setTrace([])
    try {
      const result = await request('/api/runs', { method: 'POST', body: JSON.stringify(payload(mode)) })
      setRun(result)
      const traceResult = await request(`/api/runs/${encodeURIComponent(result.run_id)}/trace`)
      setTrace(traceResult.trace || [])
      await refreshAudit()
    } catch (err) { setError(err.message) }
    finally { setBusy('') }
  }

  async function compare() {
    setBusy('compare'); setError('')
    try {
      const result = await request('/api/compare', { method: 'POST', body: JSON.stringify(payload('baseline')) })
      setComparison(result)
    } catch (err) { setError(err.message) }
    finally { setBusy('') }
  }

  async function refreshAudit() {
    try { const result = await request('/api/audit?limit=20'); setAudit(result.events || []) }
    catch (err) { setError(err.message) }
  }

  async function decide(opportunityId, value) {
    const form = decision[opportunityId] || { actor: '', note: '' }
    if (!form.actor.trim()) { setError('Enter a reviewer name before recording a decision.'); return }
    setBusy(opportunityId); setError('')
    try {
      await request(`/api/opportunities/${encodeURIComponent(opportunityId)}/decision`, {
        method: 'POST', body: JSON.stringify({ decision: value, actor: form.actor.trim(), note: form.note }),
      })
      setRun((current) => current ? {
        ...current,
        drafts: current.drafts.map((draft) => draft.opportunity_id === opportunityId ? { ...draft, status: value } : draft),
      } : current)
      await refreshAudit()
    } catch (err) { setError(err.message) }
    finally { setBusy('') }
  }

  const fixture = useMemo(() => /LOCAL_SEED_DATA|DEMO/i.test(run?.data_label || ''), [run])
  const slotsLabel = health?.marketplace_slots?.label || `${health?.marketplace_slots?.configured ?? 0}/${health?.marketplace_slots?.total ?? 3}`

  return <main className="shell">
    <header className="topbar">
      <a className="brand" href="#top"><span className="brand-mark">S</span><span>SignalPilot</span></a>
      <div className="top-meta"><span className="eyebrow">Business development intelligence</span><Badge tone={health?.status === 'ok' ? 'good' : ''}>{health?.status || 'CONNECTING'}</Badge></div>
    </header>

    <section className="hero" id="top">
      <div className="hero-copy">
        <p className="kicker">Opportunity intelligence · human reviewed</p>
        <h1>Signals in.<br /><em>Useful outreach out.</em></h1>
        <p className="lede">Turn a target market and business profile into scored opportunities, evidence, and an approval-ready next step.</p>
        <div className="hero-actions"><button className="button primary" disabled={!!busy} onClick={() => startRun('baseline')}>{busy === 'baseline' ? 'Running baseline…' : 'Run Baseline'}</button><button className="button secondary" disabled={!!busy} onClick={() => startRun('enhanced')}>{busy === 'enhanced' ? 'Running enhanced…' : 'Run Enhanced'}</button><button className="button quiet" disabled={!!busy} onClick={compare}>{busy === 'compare' ? 'Comparing…' : 'Compare Baseline vs. Enhanced'}</button></div>
        <p className="fixture-note">Backend data mode: <strong>{health?.data_mode || 'loading'}</strong> · Glasser: <strong>{health?.glasser_status || 'loading'}</strong> · Marketplace configured: <strong>{slotsLabel}</strong></p>
      </div>
      <aside className="profile-card">
        <p className="card-label">Business profile</p>
        <label>What do you sell?<textarea rows="2" value={profile.offer} onChange={(e) => updateProfile('offer', e.target.value)} /></label>
        <label>Ideal customer profile<textarea rows="3" value={profile.ideal_customer} onChange={(e) => updateProfile('ideal_customer', e.target.value)} /></label>
        <label>Geography<input value={profile.geography} onChange={(e) => updateProfile('geography', e.target.value)} /></label>
        <fieldset><legend>Signal types</legend>{SIGNAL_OPTIONS.map((option) => <label className="check" key={option}><input type="checkbox" checked={profile.signal_types.includes(option)} onChange={(e) => updateProfile('signal_types', e.target.checked ? [...profile.signal_types, option] : profile.signal_types.filter((item) => item !== option))} />{option}</label>)}</fieldset>
      </aside>
    </section>

    <JsonError error={error} retry={loadOverview} />

    <section className="section">
      <div className="section-heading"><div><p className="kicker">The workflow</p><h2>Three focused agents. One trace.</h2></div><span className="mono">{agents.length} agents returned by API</span></div>
      {agents.length ? <div className="agent-grid">{agents.map((agent, index) => <article className="agent-card" key={`${agent.address}-${index}`}><span className="agent-number">{String(index + 1).padStart(2, '0')}</span><span className="agent-icon">{['⌁', '◎', '↗'][index % 3]}</span><h3>{agent.name}</h3><p>{agent.role || agent.description || 'Role not provided'}</p><code>{agent.address}</code><Badge tone={agent.origin === 'external' ? 'external' : 'good'}>{agent.origin}</Badge></article>)}</div> : <p className="empty">No agent records returned. Retry the API request.</p>}
    </section>

    <section className="section slots-section">
      <div className="section-heading"><div><p className="kicker">Marketplace capabilities</p><h2>Configured honestly.</h2></div><span className="mono">{slotsLabel} configured</span></div>
      <div className="slot-grid">{slots.map((slot, index) => <article className="slot-card" key={slot.slot || index}><div className="row-between"><h3>{slot.name || slot.slot || `Slot ${index + 1}`}</h3><Badge tone={statusTone(slot.last_status)}>{slot.last_status || 'NOT_PROVIDED'}</Badge></div><p>Creator: {slot.creator || 'Not configured'} · Price: {slot.price ?? 'Not provided'}</p><p>{slot.limitations || 'No limitations provided by API.'}</p>{slot.marketplace_ref && <a href={slot.marketplace_ref} target="_blank" rel="noreferrer">Marketplace reference ↗</a>}</article>)}</div>
    </section>

    {comparison && <section className="section compare-section"><div className="section-heading"><div><p className="kicker">Run comparison</p><h2>Baseline vs. Enhanced</h2></div><span className="mono">{comparison.comparison_id}</span></div><div className="run-ids"><span>Baseline <code>{comparison.baseline_run_id}</code></span><span>Enhanced <code>{comparison.enhanced_run_id}</code></span></div><div className="slot-grid">{(comparison.adapter_statuses || []).map((item, i) => <div className="slot-card" key={item.slot || i}><strong>{item.slot || item.name || 'Adapter'}</strong> <Badge tone={statusTone(item.status)}>{item.status}</Badge></div>)}</div><div className="compare-grid">{(comparison.diff || []).map((item) => <article className="opportunity-card" key={item.opportunity_id}><h3>{item.company}</h3><div className="score-pair"><span>Baseline <b>{item.baseline_score}</b></span><span>Enhanced <b>{item.enhanced_score}</b></span><Badge tone={item.score_delta > 0 ? 'good' : ''}>Δ {item.score_delta > 0 ? '+' : ''}{item.score_delta}</Badge></div><p>New evidence: {(item.new_evidence || []).length}</p><p>Creator credit: {(item.creator_credits || []).join(', ') || 'None returned'}</p></article>)}</div>{!(comparison.adapter_statuses || []).some((x) => ['OK', 'CACHED'].includes(x.status)) && <p className="fixture-note">No successful external adapter result was returned; this comparison does not demonstrate marketplace enrichment.</p>}</section>}

    {run && <>
      <section className="section results-section"><div className="section-heading"><div><p className="kicker">Business intelligence report</p><h2>Qualified opportunities</h2></div><div className="run-meta"><span className="mono">Run {run.run_id} · {run.mode}</span><Badge tone={fixture ? 'warning' : 'good'}>{run.data_label || 'DATA LABEL NOT PROVIDED'}</Badge></div></div>
        {fixture && <div className="fixture-banner">LOCAL_SEED_DATA / DEMO — fixture output, not live market research.</div>}
        <div className="opportunity-grid">{(run.opportunities || []).map((opportunity) => {
          const draft = (run.drafts || []).find((item) => item.opportunity_id === opportunity.opportunity_id)
          const form = decision[opportunity.opportunity_id] || { actor: '', note: '' }
          return <article className="opportunity-card" key={opportunity.opportunity_id}>
            <div className="row-between"><div><p className="card-label">Opportunity</p><h3>{opportunity.company}</h3></div><div className="score">{opportunity.fit_score}<small>/100</small></div></div>
            <h4>Score breakdown</h4><div className="factor-list">{(opportunity.score_breakdown || []).map((factor, i) => <div className="factor" key={`${factor.name}-${i}`}><div className="row-between"><strong>{factor.name}</strong><span>{factor.points}</span></div><p>{factor.reasoning}</p></div>)}</div>
            <h4>Evidence</h4>{(opportunity.evidence || []).map((evidence) => <div className="evidence" key={evidence.evidence_id}><p>{evidence.claim}</p><div className="row-between"><Badge tone={evidence.origin === 'original' ? 'good' : 'external'}>{evidence.origin || 'origin not provided'}</Badge>{evidence.source_url && <a href={evidence.source_url.startsWith('http') ? evidence.source_url : undefined} target="_blank" rel="noreferrer">{evidence.source_url}</a>}</div>{evidence.creator_credit && <small>Creator: {evidence.creator_credit}</small>}</div>)}
            {(opportunity.gaps_or_risks || []).length > 0 && <p className="risk"><strong>Gaps to verify:</strong> {opportunity.gaps_or_risks.join(' · ')}</p>}
            <p><strong>Recommended next action:</strong> {opportunity.recommended_next_action}</p>
            {draft && <div className="draft"><div className="row-between"><h4>Outreach draft · {draft.channel}</h4><Badge tone={draft.status === 'APPROVED' ? 'good' : draft.status === 'REJECTED' ? 'bad' : 'warning'}>{draft.status || 'PENDING'}</Badge></div>{draft.subject && <p><strong>Subject:</strong> {draft.subject}</p>}<pre>{draft.body}</pre><p><strong>Next action:</strong> {draft.recommended_next_action}</p>{(draft.citations || []).map((citation, i) => <p className="citation" key={`${citation.evidence_id}-${i}`}>“{citation.claim}” ← {citation.evidence_id}{citation.creator_credit && ` · ${citation.creator_credit}`}</p>)}
              {!['APPROVED', 'REJECTED'].includes(draft.status) && <div className="decision-form"><label>Reviewer<input value={form.actor} onChange={(e) => setDecision((old) => ({ ...old, [opportunity.opportunity_id]: { ...form, actor: e.target.value } }))} placeholder="Your name" /></label><label>Note (optional)<input value={form.note} onChange={(e) => setDecision((old) => ({ ...old, [opportunity.opportunity_id]: { ...form, note: e.target.value } }))} placeholder="Review note" /></label><div className="hero-actions"><button className="button primary small" disabled={!!busy} onClick={() => decide(opportunity.opportunity_id, 'APPROVED')}>Approve</button><button className="button danger small" disabled={!!busy} onClick={() => decide(opportunity.opportunity_id, 'REJECTED')}>Reject</button></div></div>}
            </div>}
          </article>
        })}</div>
      </section>
      <section className="section"><div className="section-heading"><div><p className="kicker">Agent-to-agent trace</p><h2>Structured handoffs</h2></div><span className="mono">GET /api/runs/{run.run_id}/trace</span></div>{trace.length ? <div className="trace-list">{trace.map((event, i) => <div className="trace-row" key={`${event.seq}-${i}`}><span className="trace-index">{String(event.seq ?? i + 1).padStart(2, '0')}</span><div className="trace-main"><strong>{event.sender_name} <span className="arrow">→</span> {event.recipient_name}</strong><code>{event.sender_address} → {event.recipient_address}</code><span>{event.message_type} · {event.payload_summary}</span></div><div className="trace-output"><Badge tone={statusTone(event.status)}>{event.status}</Badge><p>{event.latency_ms == null ? 'Latency not provided' : `${Number(event.latency_ms).toFixed(1)} ms`}</p><Badge>{event.origin}</Badge></div></div>)}</div> : <p className="empty">No trace events returned for this run.</p>}</section>
    </>}

    <section className="section"><div className="section-heading"><div><p className="kicker">Append-only review history</p><h2>Audit log</h2></div><button className="button quiet small" onClick={refreshAudit}>Refresh audit</button></div>{audit.length ? <div className="audit-list">{audit.map((event, index) => <div className="audit-row" key={`${event.timestamp || ''}-${index}`}><code>{event.timestamp || 'Timestamp not provided'}</code><strong>{event.actor || 'Actor'} · {event.action || event.event || 'Event'}</strong><span>{event.opportunity_id || event.details?.opportunity_id || ''}</span></div>)}</div> : <p className="empty">No audit events returned.</p>}</section>

    <footer><span>SignalPilot / evidence first, human approved</span><span>API-connected · source labels preserved</span></footer>
  </main>
}

function statusTone(status = '') {
  if (['OK', 'CACHED', 'APPROVED', 'original'].includes(status)) return 'good'
  if (['TIMEOUT', 'ERROR', 'REJECTED'].includes(status)) return 'bad'
  if (status === 'NOT_CONFIGURED' || status === 'PENDING') return 'warning'
  return ''
}

export default App
