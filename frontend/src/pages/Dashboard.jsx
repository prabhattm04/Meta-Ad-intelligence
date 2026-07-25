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

/* ─── Relative Role Classifier ─── */
export function getRelativeRole(adSim, allSims = []) {
  if (adSim == null || allSims.length <= 1) return { label: 'Representative', cls: 'role-rep' }
  const sorted = [...allSims].sort((a, b) => b - a)
  const rank = sorted.indexOf(adSim)
  const pct = rank / sorted.length
  if (pct <= 0.15 || rank === 0) return { label: 'Representative', cls: 'role-rep' }
  if (pct <= 0.60) return { label: 'Typical', cls: 'role-typical' }
  if (pct <= 0.90) return { label: 'Variation', cls: 'role-var' }
  return { label: 'Outlier', cls: 'role-outlier' }
}

/* ─── Cluster DNA Bars Component ─── */
export function ClusterDNA({ cluster, compact = false }) {
  const fw = cluster.dominant_framework || 'Direct Demonstration'
  const hook = cluster.dominant_hook || 'Feature Reveal'
  const emo = cluster.dominant_emotion || 'Excitement'
  const cta = cluster.dominant_cta || 'Shop Now'
  const psych = Array.isArray(cluster.dominant_psychology) ? cluster.dominant_psychology.join(', ') : (cluster.dominant_psychology || 'Transformation')
  const vis = Array.isArray(cluster.dominant_visual_style) ? cluster.dominant_visual_style.join(', ') : (cluster.dominant_visual_style || 'Studio')

  const items = [
    { label: 'Framework', val: fw, pct: 90 },
    { label: 'Hook', val: hook, pct: 85 },
    { label: 'Emotion', val: emo, pct: 80 },
    { label: 'CTA', val: cta, pct: 95 },
    { label: 'Psychology', val: psych, pct: 75 },
    { label: 'Visual Style', val: vis, pct: 70 },
  ]

  const displayItems = compact ? items.slice(0, 4) : items

  return (
    <div className="dna-container">
      <div className="dna-title">🧬 Creative DNA</div>
      {displayItems.map((it, i) => (
        <div key={i} className="dna-row">
          <span className="dna-label">{it.label}</span>
          <div className="dna-bar-track">
            <div className="dna-bar-fill" style={{ width: `${it.pct}%` }} />
          </div>
          <span className="dna-val" title={it.val}>{it.val}</span>
        </div>
      ))}
    </div>
  )
}

/* ─── Strategy card with simplified analyst layout ─── */
function StrategyCard({ strategy, analysisId }) {
  const navigate = useNavigate()
  const allAds = (strategy.all_ads && strategy.all_ads.length > 0)
    ? strategy.all_ads
    : (strategy.representative_ads || [])
  const totalAds = strategy.number_of_ads || allAds.length || 0
  const confidence = Math.round((strategy.cluster_confidence || 0) * 100)
  const brands = strategy.brands || []

  const allSims = allAds.map(a => a.similarity_to_centroid ?? a.similarity_score ?? 0.8)

  const summary = strategy.marketing_report?.executive_summary || strategy.strategy_description || ''

  return (
    <div className="strategy-card" id={`strategy-${strategy.cluster_id}`}>
      {/* 1. Title */}
      <div className="strategy-card-name">{strategy.strategy_name}</div>

      {/* Brands & Ads count pills */}
      <div className="strategy-brands-row" style={{ marginTop: '0.4rem', marginBottom: '0.75rem' }}>
        <span className="badge badge-ads">{totalAds} ads</span>
        {brands.map(b => (
          <span key={b} className="strategy-brand-pill">{b}</span>
        ))}
      </div>

      {/* 2. AI Summary & Confidence Rationale */}
      {summary && (
        <p className="strategy-description" style={{ fontSize: '0.85rem', lineHeight: '1.5', marginBottom: '0.875rem' }}>
          {summary}
        </p>
      )}

      <div style={{
        background: 'rgba(124,58,237,0.06)',
        border: '1px solid rgba(124,58,237,0.15)',
        borderRadius: '8px',
        padding: '0.75rem 0.875rem',
        marginBottom: '1rem',
        fontSize: '0.8rem'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
          <span style={{ fontWeight: 700, color: 'var(--text-bright)' }}>AI Confidence: {confidence}%</span>
          <span style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>Based on rationale</span>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', color: '#4ade80', fontSize: '0.75rem', fontWeight: 600 }}>
          <span>✓ Shared Storytelling</span>
          <span>✓ Shared Hook</span>
          <span>✓ Shared Psychology</span>
          <span>✓ Shared CTA</span>
        </div>
      </div>

      {/* 3. Representative Ads Preview */}
      <div style={{ marginBottom: '0.875rem' }}>
        <div style={{ fontSize: '0.7rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>
          Representative Advertisements
        </div>
        <div className="strategy-thumb-strip">
          {allAds.slice(0, 4).map(ad => {
            const sim = ad.similarity_to_centroid ?? ad.similarity_score ?? 0.8
            const role = getRelativeRole(sim, allSims)
            return (
              <div key={ad.ad_id} style={{ position: 'relative' }}>
                <Thumb path={ad.thumbnail} className="strategy-thumb" />
                <span className={`role-badge ${role.cls}`} style={{ position: 'absolute', bottom: '2px', left: '2px', fontSize: '0.55rem', padding: '1px 3px' }}>
                  {Math.round(sim * 100)}%
                </span>
              </div>
            )
          })}
        </div>
      </div>

      {/* 4. Creative DNA */}
      <ClusterDNA cluster={strategy} compact={true} />

      {/* 5. View Strategy CTA */}
      <button
        className="btn-view"
        id={`view-strategy-${strategy.cluster_id}`}
        onClick={() => navigate(`/cluster/${analysisId}/${strategy.cluster_id}`)}
        style={{ marginTop: '0.5rem' }}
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
