import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

export default function Landing() {
  const navigate = useNavigate()
  const [inputValue, setInputValue] = useState('')
  const [brands, setBrands] = useState([])
  const [maxAds, setMaxAds] = useState(5)

  function addBrand() {
    const name = inputValue.trim()
    if (!name) return
    if (brands.some(b => b.toLowerCase() === name.toLowerCase())) {
      setInputValue('')
      return
    }
    setBrands(prev => [...prev, name])
    setInputValue('')
  }

  function removeBrand(index) {
    setBrands(prev => prev.filter((_, i) => i !== index))
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter') {
      e.preventDefault()
      addBrand()
    }
  }

  function handleAnalyze() {
    if (!brands.length) return
    navigate('/loading', { state: { brands, maxAds } })
  }

  return (
    <div className="page">
      <nav className="nav">
        <div className="nav-logo">
          <div className="nav-logo-dot" />
          Creative Intelligence
        </div>
      </nav>

      <div className="landing-page">
        <div className="landing-eyebrow">AI-Powered Creative Analysis</div>

        <h1 className="landing-title">
          Discover <span className="gradient">Creative Strategies</span>
        </h1>

        <p className="landing-sub">
          Enter one or more brand names. AI will collect their advertisements and group visually and
          semantically similar ads into Creative Strategies.
        </p>

        <div className="brand-input-panel">
          <div className="brand-input-label">Brands to Analyze</div>

          {/* Add brand row */}
          <div className="brand-add-row">
            <input
              id="brand-name-input"
              className="brand-input-field"
              type="text"
              placeholder="e.g. Nike, Zomato, Apple…"
              value={inputValue}
              onChange={e => setInputValue(e.target.value)}
              onKeyDown={handleKeyDown}
            />
            <button
              id="add-brand-btn"
              className="brand-add-btn"
              onClick={addBrand}
              disabled={!inputValue.trim()}
            >
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 5v14M5 12h14" />
              </svg>
              Add
            </button>
          </div>

          {/* Brand chip list */}
          <div className="brand-chips-list">
            {brands.length === 0 && (
              <div className="brand-empty-hint">No brands added yet. Type a brand name above.</div>
            )}
            {brands.map((brand, i) => (
              <div key={i} className="brand-chip-row">
                <div className="brand-chip-check">✓</div>
                <span className="brand-chip-name">{brand}</span>
                <button
                  className="brand-chip-remove"
                  onClick={() => removeBrand(i)}
                  title={`Remove ${brand}`}
                >
                  ✕
                </button>
              </div>
            ))}
          </div>

          {/* Options row */}
          <div className="brand-options-row">
            <span className="brand-options-label">Max ads per brand</span>
            <select
              className="brand-options-select"
              value={maxAds}
              onChange={e => setMaxAds(Number(e.target.value))}
            >
              <option value={5}>5 Ads (Fastest ~20s)</option>
              <option value={10}>10 Ads (~40s)</option>
              <option value={15}>15 Ads (~60s)</option>
              <option value={20}>20 Ads (~80s)</option>
            </select>
          </div>

          {/* Analyze button */}
          <button
            id="analyze-brands-btn"
            className="btn-primary"
            style={{ width: '100%', justifyContent: 'center' }}
            disabled={brands.length === 0}
            onClick={handleAnalyze}
          >
            {brands.length === 0
              ? 'Add brands to analyze'
              : `Analyze ${brands.length} Brand${brands.length > 1 ? 's' : ''}`}
            {brands.length > 0 && (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M5 12h14M12 5l7 7-7 7" />
              </svg>
            )}
          </button>
        </div>
      </div>
    </div>
  )
}
