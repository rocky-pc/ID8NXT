import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { fetchDashboard, type Dashboard, type Metrics } from './api'
import './styles.css'

const number = (v: number | null) => v == null ? '—' : v.toLocaleString('en-US')
const rate = (v: number | null) => v == null ? '—' : v.toFixed(2) + '%'
const latency = (v: number | null) => v == null ? '—' : number(v) + ' ms'
const date = (day: string) => new Date(day).toLocaleDateString('en-GB', {
  day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'
})

function Table({ rows, daily, expected }: {
  rows: [string, Metrics][], daily?: boolean, expected: number
}) {
  const max = rows.reduce((m, [, row]) => Math.max(m, row.rate_pct ?? 0), 0)
  return <div className="scroll" tabIndex={0} role="region"
    aria-label={daily ? 'Daily history' : 'Latest service performance'}>
    <table>
      <thead><tr>
        <th>{daily ? 'Date' : 'Service'}</th><th>Requests</th><th>Errors</th>
        <th>Error rate</th><th>Highest daily p95</th>
        {daily && <th>Services</th>}
      </tr></thead>
      <tbody>{rows.map(([key, row]) => <tr key={key}>
        <th scope="row">{daily ? date(key) : key}
          {(row.partial || row.coverage < expected) && <small>Incomplete</small>}
        </th>
        <td>{number(row.requests)}</td><td>{number(row.errors)}</td>
        <td><div className="rate">
          {max > 0 && row.rate_pct != null && rows.length > 1 &&
            <span aria-hidden="true"><i style={{width: (100 * row.rate_pct / max) + '%'}} /></span>}
          {rate(row.rate_pct)}</div></td>
        <td>{latency(row.highest_p95_ms)}</td>
        {daily && <td>{row.coverage} / {expected}</td>}
      </tr>)}</tbody>
    </table>
  </div>
}

function Overview({ data, service }: { data: Dashboard, service: string }) {
  const history = Object.entries(data.history)
  if (!history.length) return <p role="status">No usage records available.</p>
  const [day, latest] = history[0]
  const snapshot = Object.entries(data.snapshot).sort((a,b) =>
    (b[1].rate_pct ?? -1) - (a[1].rate_pct ?? -1))
  const scope = service || 'All services'
  const { signal, comparable, windows } = data
  return <>
    <p className="scope">Latest snapshot · {date(day)} · {scope}</p>
    {latest.coverage === 0 ? <p role="status">No records match this service on {date(day)}.</p> :
      <>
        <section className="cards" aria-label="Latest snapshot">
          <div> Total requests<strong>{number(latest.requests)}</strong>
            {latest.coverage} of {snapshot.length} services reporting</div>
          <div>Weighted error rate<strong>{rate(latest.rate_pct)}</strong>
            {latest.errors == null ? 'No valid error counts' : number(latest.errors) + ' errors with known traffic'}</div>
          <div>Highest reported daily p95<strong>{latency(latest.highest_p95_ms)}</strong>
            {latest.slowest ?? 'No latency reported'}</div>
        </section>
        {(latest.partial || latest.coverage < snapshot.length) &&
          <p role="status">Incomplete snapshot. Values use available observations only.</p>}
        <aside>
          {signal ? <>
            <b>Investigate {signal.service}</b> · Weighted error rate {rate(signal.previous_rate)} → {rate(signal.current_rate)}
            {' · '}Median daily p95 {latency(signal.previous_median_ms)} → {latency(signal.current_median_ms)}
          </> : comparable ? 'No comparable service rose on both measures.' :
            'Insufficient data for two complete weeks of traffic, errors and latency.'}
          {windows.length > 0 && <small>
            Seven days from {date(windows[0])} vs seven from {date(windows[1])} · {comparable} of {snapshot.length} comparable.
            {signal && ' Largest error rate rise with higher latency. Investigate before concluding an incident occurred.'}
          </small>}
        </aside>
        <h2>Service performance <span>{scope} · {date(day)}</span></h2>
        <Table rows={snapshot} expected={1} />
      </>}
    <details>
      <summary>Data quality · Full dataset · {data.issues.length} notes
        {history.some(([, row]) => row.coverage < snapshot.length || row.partial) &&
          ' · Selected history has incomplete coverage'}
      </summary>
      <ul>{data.issues.map((issue, i) => <li key={i}>{issue}</li>)}</ul>
    </details>
    <h2>Daily history <span>{scope} · {date(history[history.length - 1][0])} – {date(day)}</span></h2>
    <p>Incomplete days use available observations. A dash means missing or invalid data, or no traffic for a rate.</p>
    <Table daily rows={history} expected={snapshot.length} />
  </>
}

function App() {
  const [service, setService] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [data, setData] = useState<Dashboard>()
  const [services, setServices] = useState<string[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    const request = new AbortController()
    const timer = setTimeout(() => {
      request.abort()
      setError('Loading timed out. Check the connection and retry.')
    }, 10000)
    fetchDashboard(service, request.signal).then(result => {
      if (request.signal.aborted) return
      setServices(result.services)
      setData(result)
    }).catch(err => {
      if (!request.signal.aborted) setError(err.constructor === Error
        ? err.message : 'Could not reach the application. Check the connection and retry.')
    }).finally(() => clearTimeout(timer))
    return () => { clearTimeout(timer); request.abort() }
  }, [service, attempt])

  return <main>
    <header>
      <div><div className="brand">Operations</div><h1>Service overview</h1></div>
      <label>Service
        <select value={service} onChange={e => {
          setData(undefined)
          setError('')
          setService(e.target.value)
        }}>
          <option value="">All services</option>
          {services.map(name => <option key={name}>{name}</option>)}
        </select>
      </label>
    </header>
    {error ? <p role="alert">{error} <button onClick={() => {
      setError('')
      setAttempt(attempt + 1)
    }}>Retry</button></p> : data ? <Overview data={data} service={service} /> :
      <p role="status">Loading usage data…</p>}
  </main>
}

createRoot(document.getElementById('root')!).render(<App />)
