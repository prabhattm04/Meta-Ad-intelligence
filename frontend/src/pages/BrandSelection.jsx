import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'

export default function BrandSelection() {
  const navigate = useNavigate()
  const [brands, setBrands] = useState([])
  const [selected, setSelected] = useState([])
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.getBrands()
      .then(d => setBrands(d.brands || []))
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  function toggle(brand) {
    setSelected(s => s.includes(brand) ? s.filter(b => b !== brand) : [...s, brand])
  }

  async function run() {
    if (!selected.length) return
    setRunning(true)
    try {
      const result = await api.startAnalysis(selected)
      navigate(`/dashboard/${result.analysis_id}`)
    } catch (e) {
      setError(e.message)
      setRunning(false)
    }
  }

  if (loading) return (
    <div className="page">
      <nav className="nav"><div className="nav-logo"><div className="nav-logo-dot"/>Creative Intelligence</div></nav>
      <div className="loading-state"><div className="spinner"/><p className="loading-text">Loading brands…</p></div>
    </div>
  )

  return (
    <div className="page">
      <nav className="nav">
        <div className="nav-logo"><div className="nav-logo-dot"/>Creative Intelligence</div>
      </nav>
      <div className="brand-select-page">
        <div>
          <h2>Select Brands to Analyze</h2>
          <p style={{ color: 'var(--text-dim)', marginTop: '0.5rem', fontSize: '0.9rem' }}>
            Choose one or more brands. Our AI will cluster their ads into Creative Strategies.
          </p>
        </div>

        {error && <p style={{ color: '#f87171', fontSize: '0.875rem' }}>{error}</p>}

        <div className="brand-select-grid">
          {brands.map(b => (
            <button
              key={b}
              className={`brand-chip${selected.includes(b) ? ' selected' : ''}`}
              onClick={() => toggle(b)}
            >
              {b}
            </button>
          ))}
        </div>

        <button
          className="btn-primary"
          id="run-analysis-btn"
          disabled={!selected.length || running}
          onClick={run}
          style={{ opacity: (!selected.length || running) ? 0.5 : 1 }}
        >
          {running ? 'Analyzing…' : `Analyze ${selected.length ? `${selected.length} Brand${selected.length > 1 ? 's' : ''}` : 'Brands'}`}
          {!running && (
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 12h14M12 5l7 7-7 7"/>
            </svg>
          )}
        </button>
      </div>
    </div>
  )
}
