import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api, thumbnailUrl } from '../api/client'

/* ─── Thumbnail that gracefully falls back ─── */
function Thumb({ path, className, style }) {
  const [err, setErr] = useState(false)
  const src = thumbnailUrl(path)
  if (!src || err) {
    return <div className={className || 'strategy-thumb-placeholder'} style={style}>🖼️</div>
  }
  return (
    <img
      className={className || 'strategy-thumb'}
      src={src}
      alt=""
      style={style}
      onError={() => setErr(true)}
    />
  )
}

/* ─── Strategy card with thumbnail preview strip ─── */
function StrategyCard({ strategy, analysisId }) {
  const navigate = useNavigate()
  const repAds = strategy.representative_ads || []
  const totalAds = strategy.number_of_ads || 0
  const confidence = Math.round((strategy.cluster_confidence || 0) * 100)
  const brands = strategy.brands || []
  const overflow = totalAds - repAds.length

  return (
    <div className="strategy-card" id={`strategy-${strategy.cluster_id}`}>
      {/* Strategy name */}
      <div className="strategy-card-name">{strategy.strategy_name}</div>

      {/* Brands in this strategy */}
      {brands.length > 0 && (
        <div className="strategy-brands-row">
          {brands.map(b => (
            <span key={b} className="strategy-brand-pill">{b}</span>
          ))}
        </div>
      )}

      {/* Meta row: ads count + confidence */}
      <div className="strategy-meta">
        <span className="badge badge-ads">{totalAds} ads</span>
        <div className="confidence-bar-wrap" style={{ flex: 1 }}>
          <div className="confidence-bar-track">
            <div className="confidence-bar-fill" style={{ width: `${confidence}%` }} />
          </div>
          <span className="confidence-label">{confidence}%</span>
        </div>
      </div>

      {/* Short description */}
      {strategy.strategy_description && (
        <p className="strategy-description">{strategy.strategy_description}</p>
      )}

      {/* Thumbnail preview strip — visual proof of the grouping */}
      <div className="strategy-thumb-strip">
        {repAds.slice(0, 3).map(ad => (
          <Thumb key={ad.ad_id} path={ad.thumbnail} className="strategy-thumb" />
        ))}
        {overflow > 0 ? (
          <div className="strategy-thumb-more">+{overflow}</div>
        ) : repAds.length < 4 ? (
          <div className="strategy-thumb-placeholder" />
        ) : null}
      </div>

      {/* CTA */}
      <button
        className="btn-view"
        id={`view-strategy-${strategy.cluster_id}`}
        onClick={() => navigate(`/cluster/${analysisId}/${strategy.cluster_id}`)}
      >
        View Strategy
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M5 12h14M12 5l7 7-7 7" />
        </svg>
      </button>
    </div>
  )
}

/* ─── Main Dashboard ─── */
export default function Dashboard() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [strategies, setStrategies] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!id) return
    Promise.all([api.getAnalysis(id), api.getStrategies(id)])
      .then(([analysis, strat]) => {
        setData(analysis)
        setStrategies(strat.strategies || [])
      })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) return (
    <div className="page">
      <NavBar navigate={navigate} />
      <div className="loading-state"><div className="spinner" /><p className="loading-text">Loading analysis…</p></div>
    </div>
  )

  if (error) return (
    <div className="page">
      <NavBar navigate={navigate} />
      <div className="error-state">
        <div className="error-icon">⚠️</div>
        <h3>Failed to load</h3>
        <p className="error-message">{error}</p>
        <button className="btn-retry" onClick={() => navigate('/')}>← Back</button>
      </div>
    </div>
  )

  const brands = data?.brands_analyzed || []
  const totalAds = data?.total_ads || 0
  const realStrategies = strategies.filter(c => !c.is_noise_cluster && c.cluster_id !== 'incomplete')
  const summary = data?.executive_summary || ''
  const skippedCount = data?.ads_skipped || 0

  return (
    <div className="page">
      <NavBar navigate={navigate} />

      <div className="container">
        {/* ── Incomplete Ads Warning ── */}
        {skippedCount > 0 && (
          <div style={{
            padding: '1rem 1.25rem',
            borderRadius: '12px',
            border: '1px solid rgba(245, 158, 11, 0.3)',
            backgroundColor: 'rgba(245, 158, 11, 0.08)',
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.75rem',
            color: '#fbbf24'
          }}>
            <span style={{ fontSize: '1.25rem' }}>⚠️</span>
            <div>
              <strong style={{ fontSize: '0.95rem' }}>{skippedCount} {skippedCount === 1 ? 'Ad' : 'Ads'} Analysis Incomplete</strong>
              <div style={{ fontSize: '0.85rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                Some advertisements did not complete creative extraction successfully and were excluded from strategy clustering.
              </div>
            </div>
          </div>
        )}

        {/* ── Summary Bar ── */}
        <div className="summary-bar">
          <div className="summary-bar-inner">
            <div>
              <div className="summary-stats">
                <div className="summary-stat">
                  <div className="summary-stat-value">{brands.length}</div>
                  <div className="summary-stat-label">Brands</div>
                </div>
                <div className="summary-stat">
                  <div className="summary-stat-value">{totalAds}</div>
                  <div className="summary-stat-label">Ads Analyzed</div>
                </div>
                <div className="summary-stat">
                  <div className="summary-stat-value accent">{realStrategies.length}</div>
                  <div className="summary-stat-label">Creative Strategies</div>
                </div>
              </div>
              {brands.length > 0 && (
                <div className="summary-brands-row" style={{ marginTop: '0.75rem' }}>
                  {brands.map(b => <span key={b} className="summary-brand-tag">{b}</span>)}
                </div>
              )}
            </div>

            {summary && (
              <div className="summary-ai">
                <div className="summary-ai-label">✦ AI Summary</div>
                <p>{summary}</p>
              </div>
            )}
          </div>
        </div>

        {/* ── Strategy Grid ── */}
        <div className="section-header">
          <span className="section-title">Creative Strategies</span>
          <span className="section-count">{realStrategies.length}</span>
          <div className="section-divider" />
        </div>

        {realStrategies.length === 0 ? (
          <div className="empty-state">
            <div className="error-icon">🔍</div>
            <h3>No strategies found</h3>
            <p className="error-message">Run an analysis with more ads to discover creative strategies.</p>
          </div>
        ) : (
          <div className="strategies-grid" style={{ marginBottom: '4rem' }}>
            {realStrategies.map(strategy => (
              <StrategyCard key={strategy.cluster_id} strategy={strategy} analysisId={id} />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

function NavBar({ navigate }) {
  return (
    <nav className="nav">
      <div className="nav-logo"><div className="nav-logo-dot" />Creative Intelligence</div>
      <button className="nav-back" onClick={() => navigate('/')}>
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        New Analysis
      </button>
    </nav>
  )
}
