import { useState, useEffect, useCallback } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api, thumbnailUrl } from '../api/client'

/* ─── Ad Detail Modal ─── */
function AdModal({ ad, onClose }) {
  const [imgErr, setImgErr] = useState(false)
  const src = thumbnailUrl(ad.thumbnail)
  const score = ad.similarity_to_centroid ?? ad.similarity_score
  const scorePct = score != null ? `${Math.round(score * 100)}%` : null

  const recipe = ad.creative_recipe || {}
  const flow = recipe.recipe_flow || []
  const tags = [
    recipe.dominant_framework,
    recipe.dominant_hook,
    recipe.dominant_emotion,
    recipe.dominant_cta,
    ...(recipe.dominant_psychology || []),
  ].filter(Boolean)

  // Close on Escape key
  useEffect(() => {
    function onKey(e) { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-panel" onClick={e => e.stopPropagation()}>
        {/* Image */}
        <div className="modal-img-wrap">
          {src && !imgErr
            ? <img className="modal-img" src={src} alt={ad.brand} onError={() => setImgErr(true)} />
            : <div className="modal-no-img">🖼️</div>
          }
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        {/* Info */}
        <div className="modal-body">
          <div className="modal-brand">{ad.brand || 'Unknown Brand'}</div>
          <div className="modal-meta">
            <span className="modal-ad-id">ID: {ad.ad_id}</span>
            {scorePct && (
              <span className="modal-match">
                <svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2L15.09 8.26L22 9.27L17 14.14L18.18 21.02L12 17.77L5.82 21.02L7 14.14L2 9.27L8.91 8.26L12 2Z" /></svg>
                {scorePct} match
              </span>
            )}
          </div>

          {/* Creative Recipe */}
          {(flow.length > 0 || tags.length > 0) && (
            <>
              <hr className="modal-recipe-divider" />
              <div className="modal-recipe-title">Creative Recipe</div>

              {flow.length > 0 && (
                <div className="recipe-flow" style={{ marginBottom: '1rem' }}>
                  {flow.map((step, i) => {
                    const label = typeof step === 'string' ? step : step.stage || step.type || JSON.stringify(step)
                    return (
                      <span key={i}>
                        <span className="recipe-flow-step">{label}</span>
                        {i < flow.length - 1 && <span className="recipe-flow-arrow"> → </span>}
                      </span>
                    )
                  })}
                </div>
              )}

              {tags.length > 0 && (
                <div className="recipe-tags">
                  {tags.map((t, i) => <span key={i} className="recipe-tag">{t}</span>)}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}

/* ─── Single Ad Card ─── */
function AdCard({ ad, isRepresentative, onClick }) {
  const [imgErr, setImgErr] = useState(false)
  const src = thumbnailUrl(ad.thumbnail)

  return (
    <div
      className={`ad-card${isRepresentative ? ' is-representative' : ''}`}
      id={`ad-${ad.ad_id}`}
      onClick={() => onClick(ad)}
    >
      <div className="ad-card-thumb-wrap">
        {src && !imgErr
          ? <img className="ad-card-thumb" src={src} alt={ad.brand} loading="lazy" onError={() => setImgErr(true)} />
          : <div className="ad-card-no-thumb">🖼️</div>
        }
        {isRepresentative && (
          <div className="ad-rep-badge">★ Representative</div>
        )}
      </div>
      <div className="ad-card-info">
        <div className="ad-card-brand">{ad.brand || 'Unknown'}</div>
        <div className="ad-card-sub">
          {ad.recipe_hash ? ad.recipe_hash.split('|')[0].replace('FORMAT_', '') : 'Advertisement'}
        </div>
      </div>
    </div>
  )
}

/* ─── Creative Recipe Section ─── */
function RecipeSection({ cluster }) {
  const flow = cluster.common_recipe_flow || []
  const tags = [
    cluster.dominant_framework,
    cluster.dominant_hook,
    cluster.dominant_emotion,
    cluster.dominant_cta,
    ...(cluster.dominant_visual_style || []),
    ...(cluster.dominant_psychology || []),
  ].filter(Boolean)

  if (flow.length === 0 && tags.length === 0) return null

  return (
    <div className="recipe-section">
      <div className="recipe-section-title">Creative Recipe</div>
      {flow.length > 0 && (
        <div className="recipe-flow" style={{ marginBottom: '1rem' }}>
          {flow.map((step, i) => {
            const label = typeof step === 'string' ? step : step.stage || step.type || JSON.stringify(step)
            return (
              <span key={i}>
                <span className="recipe-flow-step">{label}</span>
                {i < flow.length - 1 && <span className="recipe-flow-arrow"> → </span>}
              </span>
            )
          })}
        </div>
      )}
      {tags.length > 0 && (
        <div className="recipe-tags">
          {tags.map((t, i) => <span key={i} className="recipe-tag">{t}</span>)}
        </div>
      )}
    </div>
  )
}

/* ─── Main Cluster Detail Page ─── */
export default function ClusterDetail() {
  const { analysisId, clusterId } = useParams()
  const navigate = useNavigate()
  const [cluster, setCluster] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [selectedAd, setSelectedAd] = useState(null)

  useEffect(() => {
    if (!analysisId || !clusterId) return
    api.getClusters(analysisId)
      .then(d => {
        const found = (d.clusters || []).find(c => c.cluster_id === clusterId)
        if (!found) throw new Error(`Strategy "${clusterId}" not found.`)
        setCluster(found)
      })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [analysisId, clusterId])

  const closeModal = useCallback(() => setSelectedAd(null), [])

  if (loading) return (
    <div className="page cluster-detail">
      <NavBar analysisId={analysisId} navigate={navigate} />
      <div className="loading-state"><div className="spinner" /><p className="loading-text">Loading strategy…</p></div>
    </div>
  )

  if (error || !cluster) return (
    <div className="page cluster-detail">
      <NavBar analysisId={analysisId} navigate={navigate} />
      <div className="error-state">
        <div className="error-icon">⚠️</div>
        <h3>Strategy not found</h3>
        <p className="error-message">{error}</p>
        <button className="btn-retry" onClick={() => navigate(`/dashboard/${analysisId}`)}>← All Strategies</button>
      </div>
    </div>
  )

  // All ads — use all_ads if available, fall back to representative_ads
  const allAds = (cluster.all_ads && cluster.all_ads.length > 0)
    ? cluster.all_ads
    : (cluster.representative_ads || [])
  const repIds = new Set((cluster.representative_ads || []).map(a => a.ad_id))

  const confidence = Math.round((cluster.cluster_confidence || 0) * 100)

  return (
    <div className="page cluster-detail">
      <NavBar analysisId={analysisId} navigate={navigate} />

      <div className="container">
        {/* ── Strategy Header ── */}
        <div className="strategy-header">
          <div className="strategy-eyebrow">Creative Strategy</div>
          <h1>{cluster.strategy_name}</h1>
          <div className="strategy-header-meta">
            <span className="badge badge-ads">{cluster.number_of_ads} ads</span>
            <span className="badge badge-goal" style={{ background: 'rgba(124,58,237,0.1)', color: 'var(--accent-2)', border: '1px solid rgba(124,58,237,0.2)' }}>
              {confidence}% confidence
            </span>
            {(cluster.brands || []).map(b => (
              <span key={b} className="badge" style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid var(--border-bright)', color: 'var(--text)' }}>{b}</span>
            ))}
          </div>
          {cluster.strategy_description && (
            <p className="strategy-summary">{cluster.strategy_description}</p>
          )}
        </div>

        {/* ── Advertisements Grid — THE HERO ── */}
        <div className="ads-section">
          <div className="ads-section-header">
            <div className="ads-section-title">Advertisements in this Strategy</div>
            <div className="ads-section-count">{allAds.length} ads</div>
          </div>

          {allAds.length === 0 ? (
            <div className="empty-state">
              <div className="error-icon">📂</div>
              <h3>No advertisements</h3>
              <p className="error-message">Run the analysis again with a fresh dataset.</p>
            </div>
          ) : (
            <div className="ads-grid">
              {allAds.map(ad => (
                <AdCard
                  key={ad.ad_id}
                  ad={ad}
                  isRepresentative={repIds.has(ad.ad_id)}
                  onClick={setSelectedAd}
                />
              ))}
            </div>
          )}
        </div>

        {/* ── Creative Recipe — below ads ── */}
        <RecipeSection cluster={cluster} />
      </div>

      {/* ── Ad Detail Modal ── */}
      {selectedAd && <AdModal ad={selectedAd} onClose={closeModal} />}
    </div>
  )
}

function NavBar({ analysisId, navigate }) {
  return (
    <nav className="nav">
      <div className="nav-logo"><div className="nav-logo-dot" />Creative Intelligence</div>
      <button className="nav-back" onClick={() => navigate(`/dashboard/${analysisId}`)}>
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        All Strategies
      </button>
    </nav>
  )
}
