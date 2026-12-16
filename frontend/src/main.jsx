import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Activity, ArrowDownRight, ArrowRight, ArrowUpRight, ChartNoAxesCombined, CircleHelp, Clock3, Code2, LayoutDashboard, Menu, Minus, Shield, Sparkles, X } from 'lucide-react'
import { example } from './example'
import './styles.css'

const agents = [
  { key: 'bull', name: 'Bullish', label: 'Upside case', icon: ArrowUpRight },
  { key: 'bear', name: 'Bearish', label: 'Downside case', icon: ArrowDownRight },
  { key: 'neutral', name: 'Neutral', label: 'Balanced view', icon: Minus },
]

async function api(path, options) {
  const response = await fetch(path, options)
  const data = await response.json()
  if (!response.ok || data.success === false) {
    const detail = data.detail || data.error
    throw new Error(Array.isArray(detail) ? detail.map(item => item.msg).join('. ') : detail || 'The request failed.')
  }
  return data
}

function price(value, currency) {
  if (value == null) return '—'
  return /^[A-Z]{3}$/.test(currency || '')
    ? new Intl.NumberFormat(undefined, { style: 'currency', currency }).format(value)
    : Number(value).toFixed(2)
}

function Metric({ title, value, description, icon: Icon }) {
  return <article className="metric"><span className="metric-label">{title}<Icon size={17} /></span><strong>{value}</strong><small>{description}</small></article>
}

function Overview({ result, isExample }) {
  const { market_data: market, final_decision: decision } = result
  if (!decision) return <p>No decision returned.</p>
  const change = market.price_change_pct
  const tone = decision.investment_signal.includes('BUY') ? 'bull' : decision.investment_signal.includes('SELL') ? 'bear' : 'neutral'
  return <>
    <div className="result-heading">
      <div className="security"><div className="ticker-mark">{result.ticker.slice(0, 2)}</div><div><h2>{result.ticker} <span>{market.company_name}</span></h2><p>{[market.exchange, market.currency].filter(Boolean).join(' · ') || 'Equity analysis'}</p></div></div>
      {isExample && <span className="example-tag">Illustrative sample</span>}
    </div>
    <div className="metrics">
      <Metric title="Market price" value={price(market.current_price, market.currency)} description={change == null ? 'Price change unavailable' : `${change > 0 ? '+' : ''}${change.toFixed(2)}% vs. previous close`} icon={ChartNoAxesCombined} />
      <Metric title="Composite score" value={`${decision.overall_score.toFixed(1)} / 100`} description="Weighted agent scores" icon={Activity} />
      <Metric title="Agent confidence" value={`${decision.overall_confidence.toFixed(1)}%`} description="Weighted self-reported confidence" icon={Sparkles} />
      <Metric title="Risk level" value={decision.risk_label} description="Neutral agent assessment" icon={Shield} />
    </div>
    <div className="insights">
      <section className="panel decision">
        <div className="panel-heading"><h2>Final decision</h2><span className={`signal ${tone}`}>{decision.investment_signal}</span></div>
        <p>{decision.short_explanation}</p>
        <div className="drivers">
          {[[decision.key_catalysts, 'Catalysts', 'bull'], [decision.key_risks, 'Risks', 'bear']].map(([items, title, className]) => <div key={title}><h3 className={className}>{title}</h3>{items?.length ? <ul>{items.map((item, index) => <li key={index}>{item}</li>)}</ul> : <p>None reported</p>}</div>)}
        </div>
      </section>
      <section className="panel">
        <div className="panel-heading"><h2>Agent scores</h2><span className="muted">Out of 100</span></div>
        <div className="scores">{agents.map(({ key, name, icon: Icon }) => {
          const score = decision[`${key}_score`]
          return <div className={`score ${key}`} key={key}><div><span><Icon size={15} />{name}</span><strong>{score.toFixed(1)}</strong></div><div className="track"><div style={{ width: `${Math.max(0, Math.min(100, score))}%` }} /></div></div>
        })}</div>
      </section>
    </div>
    <section className="transcript">
      <div className="section-heading"><h2>Agent debate</h2><span className="muted">{decision.debate_rounds_completed} {decision.debate_rounds_completed === 1 ? 'round' : 'rounds'} completed</span></div>
      {result.full_transcript?.map((round, index) => <details key={round.round} open={index === result.full_transcript.length - 1 || undefined}>
        <summary>Round {round.round}</summary>
        <div className="agent-cards">{agents.map(({ key, name, label, icon: Icon }) => {
          const response = round[key]
          return <article className="agent-card" key={key}><span className={key}><Icon size={17} />{name}</span><small>{label}</small><p>{response?.error || response?.reasoning || response?.summary || 'No response recorded.'}</p></article>
        })}</div>
      </details>)}
    </section>
  </>
}

function History() {
  const [state, setState] = useState({ loading: true })
  useEffect(() => {
    const controller = new AbortController()
    api('/history', { signal: controller.signal }).then(data => setState({ data })).catch(error => {
      if (!controller.signal.aborted) setState({ error: error.message })
    })
    return () => controller.abort()
  }, [])
  return <section className="panel">
    <h2>Forecast history</h2>
    {state.loading ? <p role="status">Loading history…</p> : state.error ? <p role="alert">{state.error}</p> : !state.data.predictions.length ? <p>Completed forecasts will appear here.</p> :
      <div className="table-wrap"><table><thead><tr><th>Ticker</th><th>Signal</th><th>Score</th><th>Model</th><th>Created</th></tr></thead><tbody>{state.data.predictions.map(item => <tr key={item.id}><td>{item.ticker}</td><td>{item.investment_signal}</td><td>{item.overall_score}</td><td>{item.model_used}</td><td>{item.created_at}</td></tr>)}</tbody></table></div>}
  </section>
}

function App() {
  const [view, setView] = useState('overview')
  const [menu, setMenu] = useState(false)
  const [ticker, setTicker] = useState('AAPL')
  const [model, setModel] = useState('')
  const [rounds, setRounds] = useState(3)
  const [health, setHealth] = useState(null)
  const [result, setResult] = useState(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    const refresh = () => api('/health', { signal: controller.signal }).then(setHealth).catch(() => {
      if (!controller.signal.aborted) setHealth(false)
    })
    refresh()
    const timer = setInterval(refresh, 30000)
    return () => { controller.abort(); clearInterval(timer) }
  }, [])

  async function runForecast(event) {
    event.preventDefault()
    if (pending || !ticker.trim()) return
    setPending(true)
    setError('')
    try {
      const forecast = await api('/forecast', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ticker: ticker.trim(), rounds, model: model.trim() || null }),
      })
      setResult(forecast)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setPending(false)
    }
  }

  function navigate(next) {
    setView(next)
    setMenu(false)
  }

  const provider = { gemini: 'Gemini', openrouter: 'OpenRouter' }[health?.llm_provider] || 'Ollama'
  const llmStatus = health?.llm_status || health?.ollama_status
  const providerReady = llmStatus === 'configured' || llmStatus === 'connected'
  const backendStatus = health === null ? 'Checking API' : health === false ? 'API unavailable'
    : llmStatus === 'configured' ? `${provider} configured` : llmStatus === 'missing_key' ? `${provider} key required`
    : llmStatus === 'connected' ? 'Ollama connected' : 'Ollama unavailable'
  return <div className="shell">
    <aside className={menu ? 'sidebar menu-open' : 'sidebar'}>
      <div className="brand"><div className="brand-mark"><Activity size={23} /></div><span>Market Debate<small>Financial forecasting</small></span></div>
      <nav aria-label="Workspace">
        <button aria-current={view === 'overview' ? 'page' : undefined} onClick={() => navigate('overview')}><LayoutDashboard size={17} /> Forecast overview</button>
        <button aria-current={view === 'history' ? 'page' : undefined} onClick={() => navigate('history')}><Clock3 size={17} /> Forecast history</button>
      </nav>
      <div className="sidebar-footer"><a href="/docs" target="_blank" rel="noreferrer"><Code2 size={17} /> API documentation <ArrowUpRight size={13} /></a></div>
    </aside>
    <div className="workspace">
      <header className="topbar"><button className="menu-button" onClick={() => setMenu(!menu)} aria-label={menu ? 'Close menu' : 'Open menu'} aria-expanded={menu}>{menu ? <X size={20} /> : <Menu size={20} />}</button><span>{view === 'overview' ? 'Forecast overview' : 'Forecast history'}</span><span className="connection" role="status"><i className={providerReady ? 'connected' : ''} />{backendStatus}</span></header>
      <main>
        <div className="intro"><h1>{view === 'overview' ? 'Forecast overview' : 'Forecast history'}</h1><p>{view === 'overview' ? 'Compare bullish, bearish, and neutral perspectives on a stock.' : 'Review forecasts saved by the analysis engine.'}</p></div>
        {view === 'history' ? <History /> : <>
          <form className="forecast-form" onSubmit={runForecast}>
            <label>Stock ticker<input value={ticker} onChange={event => setTicker(event.target.value.toUpperCase())} required maxLength={10} placeholder="e.g. AAPL" /></label>
            <label>{provider} model<input value={model} onChange={event => setModel(event.target.value)} placeholder={health?.model || 'Default model'} /></label>
            <label>Debate rounds<select value={rounds} onChange={event => setRounds(Number(event.target.value))}>{[1, 2, 3].map(round => <option key={round} value={round}>{round} {round === 1 ? 'round' : 'rounds'}</option>)}</select></label>
            <button className="primary" disabled={pending || !ticker.trim()}>{pending ? 'Running…' : 'Run forecast'} <ArrowRight size={17} /></button>
          </form>
          {pending && <p className="notice" role="status">Gathering market data and running the agent debate. This can take several minutes.</p>}
          {error && <p className="notice error" role="alert">{error}</p>}
          {!result && <p className="notice"><CircleHelp size={16} /> Sample data is displayed until a live forecast completes.</p>}
          <Overview result={result || example} isExample={!result} />
          <footer>Research and educational use only. Agent scores and confidence are heuristic.</footer>
        </>}
      </main>
    </div>
  </div>
}

createRoot(document.getElementById('root')).render(<App />)
