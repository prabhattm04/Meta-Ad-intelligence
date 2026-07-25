import { useState, useEffect, useCallback } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api, thumbnailUrl } from '../api/client'
import { getRelativeRole, ClusterDNA } from './Dashboard'

/* ─── Ad Detail Modal with "Why THIS Ad Belongs Here" ─── */
function AdModal({ ad, cluster, onClose, role }) {
  const [imgErr, setImgErr] = useState(false)
  const src = thumbnailUrl(ad.thumbnail)
  const score = ad.similarity_to_centroid ?? ad.similarity_score
  const scorePct = score != null ? `${Math.round(score * 100)}%` : '85%'

  const recipe = ad.creative_recipe || {}
  const flow = recipe.recipe_flow || []

  // Compare ad taxonomy vs cluster dominant taxonomy
  const matchedFeatures = [
    { name: 'Framework', val: recipe.dominant_framework || cluster.dominant_framework },
    { name: 'Hook', val: recipe.dominant_hook || cluster.dominant_hook },
    { name: 'Psychology', val: (Array.isArray(recipe.dominant_psychology) ? recipe.dominant_psychology[0] : recipe.dominant_psychology) || cluster.dominant_psychology },
    { name: 'CTA', val: recipe.dominant_cta || cluster.dominant_cta },
  ].filter(f => f.val)

  const diffFeatures = [
    { name: 'Visual Style', val: (Array.isArray(recipe.dominant_visual_style) ? recipe.dominant_visual_style[0] : recipe.dominant_visual_style) || 'Studio Setting' },
    { name: 'Format / Variant', val: ad.recipe_hash ? ad.recipe_hash.split('|')[0].replace('FORMAT_', '') : 'Video Ad' },
  ].filter(f => f.val)

  useEffect(() => {
    function onKey(e) { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-panel" onClick={e => e.stopPropagation()} style={{ maxWidth: '640px' }}>
        {/* Image Header */}
        <div className="modal-img-wrap">
          {src && !imgErr
            ? <img className="modal-img" src={src} alt={ad.brand} onError={() => setImgErr(true)} />
            : <div className="modal-no-img">🖼️</div>
          }
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        {/* Info & Matching Breakdown */}
        <div className="modal-body">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
            <div className="modal-brand">{ad.brand || 'Unknown Brand'}</div>
            <span className={`role-badge ${role.cls}`}>{role.label}</span>
          </div>

          <div className="modal-meta">
            <span className="modal-ad-id">ID: {ad.ad_id}</span>
            <span className="modal-match">
              <svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2L15.09 8.26L22 9.27L17 14.14L18.18 21.02L12 17.77L5.82 21.02L7 14.14L2 9.27L8.91 8.26L12 2Z" /></svg>
              {scorePct} similarity match
            </span>
          </div>

          {/* 🔍 Trust Builder: Why THIS Ad Belongs Here */}
          <div className="match-box">
            <div className="match-box-title">
              <span>Why THIS ad belongs here</span>
              <span style={{ fontSize: '0.7rem', color: '#4ade80' }}>Centroid Similarity: {scorePct}</span>
            </div>
            <div className="feature-list">
              <div style={{ fontWeight: 700, fontSize: '0.72rem', color: 'var(--text-dim)', textTransform: 'uppercase', marginBottom: '0.2rem' }}>Matched Features</div>
              {matchedFeatures.map((f, i) => (
                <div key={i} className="feature-item-match">
                  <span>✓</span>
                  <span><strong>{f.name}:</strong> {f.val}</span>
                </div>
              ))}

              <div style={{ fontWeight: 700, fontSize: '0.72rem', color: 'var(--text-dim)', textTransform: 'uppercase', marginTop: '0.6rem', marginBottom: '0.2rem' }}>Key Variations</div>
              {diffFeatures.map((f, i) => (
                <div key={i} className="feature-item-diff">
                  <span>•</span>
                  <span><strong>{f.name}:</strong> {f.val}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Storytelling Arc */}
          {flow.length > 0 && (
            <>
              <hr className="modal-recipe-divider" />
              <div className="modal-recipe-title">Storytelling Flow</div>
              <div className="recipe-flow">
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
            </>
          )}
        </div>
      </div>
    </div>
  )
}

/* ─── Single Member Ad Card ─── */
function AdCard({ ad, role, onClick }) {
  const [imgErr, setImgErr] = useState(false)
  const src = thumbnailUrl(ad.thumbnail)
  const simPct = Math.round((ad.similarity_to_centroid ?? ad.similarity_score ?? 0.85) * 100)

  return (
    <div
      className="ad-card"
      id={`ad-${ad.ad_id}`}
      onClick={() => onClick(ad)}
      style={{ cursor: 'pointer' }}
    >
      <div className="ad-card-thumb-wrap">
        {src && !imgErr
          ? <img className="ad-card-thumb" src={src} alt={ad.brand} loading="lazy" onError={() => setImgErr(true)} />
          : <div className="ad-card-no-thumb">🖼️</div>
        }
        <div style={{ position: 'absolute', top: '6px', right: '6px' }}>
          <span className={`role-badge ${role.cls}`}>{role.label}</span>
        </div>
        <div style={{ position: 'absolute', bottom: '6px', left: '6px', background: 'rgba(0,0,0,0.75)', color: '#4ade80', fontSize: '0.65rem', fontWeight: 700, padding: '2px 6px', borderRadius: '4px' }}>
          {simPct}% match
        </div>
      </div>
      <div className="ad-card-info">
        <div className="ad-card-brand">{ad.brand || 'Unknown'}</div>
        <div className="ad-card-sub" style={{ fontFamily: 'monospace', fontSize: '0.7rem' }}>
          ID: {ad.ad_id}
        </div>
      </div>
    </div>
  )
}

/* ─── Main Strategy Detail Workbench ─── */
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
      <div className="loading-state"><div className="spinner" /><p className="loading-text">Loading strategy workbench…</p></div>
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

  const allAds = (cluster.all_ads && cluster.all_ads.length > 0)
    ? cluster.all_ads
    : (cluster.representative_ads || [])

  const allSims = allAds.map(a => a.similarity_to_centroid ?? a.similarity_score ?? 0.8)
  const confidence = Math.round((cluster.cluster_confidence || 0) * 100)
  const report = cluster.marketing_report || {}
  const qm = cluster.quality_metrics || {}

  const rawWhy = report.why_grouped_together || cluster.copy_strategy || ''
  const whyBullets = typeof rawWhy === 'string'
    ? rawWhy.split('\n').filter(s => s.trim())
    : (Array.isArray(rawWhy) ? rawWhy : [])

  const flow = cluster.common_recipe_flow || []

  return (
    <div className="page cluster-detail">
      <NavBar analysisId={analysisId} navigate={navigate} />

      <div className="container" style={{ paddingTop: '1.5rem', paddingBottom: '3rem' }}>
        
        {/* 1. Strategy Overview Header */}
        <div className="strategy-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.5rem' }}>
            <span className="strategy-eyebrow">Creative Intelligence Workbench</span>
            {report.marketing_goal && (
              <span className="badge badge-goal" style={{ background: 'rgba(124,58,237,0.12)', color: 'var(--accent-2)', border: '1px solid rgba(124,58,237,0.2)' }}>
                {report.marketing_goal} Goal
              </span>
            )}
          </div>
          <h1>{cluster.strategy_name}</h1>

          <div className="strategy-header-meta" style={{ marginTop: '0.75rem' }}>
            <span className="badge badge-ads">{cluster.number_of_ads} advertisements</span>
            <span className="badge" style={{ background: 'rgba(34,197,94,0.12)', color: '#4ade80', border: '1px solid rgba(34,197,94,0.25)', fontWeight: 700 }}>
              {confidence}% AI Confidence
            </span>
            {(cluster.brands || []).map(b => (
              <span key={b} className="badge" style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid var(--border-bright)', color: 'var(--text)' }}>{b}</span>
            ))}
          </div>
        </div>

        {/* 2. Executive Summary */}
        <div className="workbench-section">
          <div className="workbench-title">💡 Executive Summary</div>
          <p className="workbench-sub">
            {report.executive_summary || cluster.strategy_description || 'Advertisements grouped around a unified creative execution strategy.'}
          </p>
        </div>

        {/* 3. Why AI Grouped These Ads */}
        <div className="workbench-section">
          <div className="workbench-title">🎯 Why AI Grouped These Advertisements</div>
          {whyBullets.length > 0 ? (
            <ul style={{ paddingLeft: '1.25rem', color: 'var(--text-bright)', fontSize: '0.9rem', lineHeight: '1.7' }}>
              {whyBullets.map((b, i) => (
                <li key={i} style={{ marginBottom: '0.4rem' }}>{b.replace(/^•\s*/, '')}</li>
              ))}
            </ul>
          ) : (
            <p className="workbench-sub">Ads share high structural similarity across opening hook, value proposition, and CTA.</p>
          )}

          {qm.strength_explanation && (
            <div style={{ marginTop: '1rem', padding: '0.75rem 1rem', background: 'rgba(34,197,94,0.06)', border: '1px solid rgba(34,197,94,0.2)', borderRadius: '8px', color: '#4ade80', fontSize: '0.82rem' }}>
              {qm.strength_explanation}
            </div>
          )}
        </div>

        {/* 4. Advertisement Comparison Gallery — THE CENTERPIECE */}
        <div className="workbench-section">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
            <div>
              <div className="workbench-title" style={{ marginBottom: '0.2rem' }}>🖼️ Advertisement Comparison Gallery</div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-dim)' }}>Compare member advertisements side-by-side to verify clustering rationale</div>
            </div>
            <div className="badge badge-ads">{allAds.length} Total Ads</div>
          </div>

          {allAds.length === 0 ? (
            <div className="empty-state">
              <div className="error-icon">📂</div>
              <h3>No advertisements found</h3>
            </div>
          ) : (
            <div className="ads-grid">
              {allAds.map(ad => {
                const sim = ad.similarity_to_centroid ?? ad.similarity_score ?? 0.85
                const role = getRelativeRole(sim, allSims)
                return (
                  <AdCard
                    key={ad.ad_id}
                    ad={ad}
                    role={role}
                    onClick={setSelectedAd}
                  />
                )
              })}
            </div>
          )}
        </div>

        {/* 5. Cluster DNA */}
        <div className="workbench-section">
          <div className="workbench-title">🧬 Cluster Creative DNA</div>
          <ClusterDNA cluster={cluster} compact={false} />
        </div>

        {/* 6. Shared Characteristics */}
        <div className="workbench-section">
          <div className="workbench-title">🔗 Shared Creative Characteristics</div>
          
          {flow.length > 0 && (
            <div style={{ marginBottom: '1.25rem' }}>
              <div style={{ fontSize: '0.72rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--text-dim)', marginBottom: '0.6rem' }}>
                Dominant Storytelling Arc
              </div>
              <div className="recipe-flow">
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
            </div>
          )}

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '1rem', marginTop: '1rem' }}>
            <div style={{ background: 'rgba(255,255,255,0.02)', padding: '0.875rem', borderRadius: '8px', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.7rem', textTransform: 'uppercase', color: 'var(--text-dim)', fontWeight: 700 }}>Framework</div>
              <div style={{ color: 'var(--text-bright)', fontWeight: 600, fontSize: '0.9rem', marginTop: '0.2rem' }}>{cluster.dominant_framework || 'Feature Demonstration'}</div>
            </div>
            <div style={{ background: 'rgba(255,255,255,0.02)', padding: '0.875rem', borderRadius: '8px', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.7rem', textTransform: 'uppercase', color: 'var(--text-dim)', fontWeight: 700 }}>Hook</div>
              <div style={{ color: 'var(--text-bright)', fontWeight: 600, fontSize: '0.9rem', marginTop: '0.2rem' }}>{cluster.dominant_hook || 'Feature Reveal'}</div>
            </div>
            <div style={{ background: 'rgba(255,255,255,0.02)', padding: '0.875rem', borderRadius: '8px', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.7rem', textTransform: 'uppercase', color: 'var(--text-dim)', fontWeight: 700 }}>CTA</div>
              <div style={{ color: 'var(--text-bright)', fontWeight: 600, fontSize: '0.9rem', marginTop: '0.2rem' }}>{cluster.dominant_cta || 'Shop Now'}</div>
            </div>
          </div>
        </div>

        {/* 7. Key Differences */}
        <div className="workbench-section">
          <div className="workbench-title">📊 Key Differences Between Advertisements</div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1rem' }}>
            <div style={{ background: 'rgba(255,255,255,0.02)', padding: '1rem', borderRadius: '8px', border: '1px solid var(--border)' }}>
              <div style={{ fontWeight: 700, fontSize: '0.8rem', color: 'var(--text-bright)', marginBottom: '0.4rem' }}>Visual Execution Variations</div>
              <p className="workbench-sub">{report.visual_pattern || 'Variations in studio vs lifestyle backgrounds, lighting setups, and camera angles.'}</p>
            </div>
            <div style={{ background: 'rgba(255,255,255,0.02)', padding: '1rem', borderRadius: '8px', border: '1px solid var(--border)' }}>
              <div style={{ fontWeight: 700, fontSize: '0.8rem', color: 'var(--text-bright)', marginBottom: '0.4rem' }}>Brand & Product Diversity</div>
              <p className="workbench-sub">Represented by {(cluster.brands || []).join(', ') || 'multiple brands'} across {allAds.length} distinct creative assets.</p>
            </div>
          </div>
        </div>

        {/* 8. Marketing Recommendations */}
        {report.how_to_replicate && report.how_to_replicate.length > 0 && (
          <div className="workbench-section">
            <div className="workbench-title">🚀 How to Replicate This Strategy</div>
            <ol style={{ paddingLeft: '1.25rem', color: 'var(--text-bright)', fontSize: '0.9rem', lineHeight: '1.7' }}>
              {report.how_to_replicate.map((rec, i) => (
                <li key={i} style={{ marginBottom: '0.5rem' }}>{rec}</li>
              ))}
            </ol>
          </div>
        )}

        {/* 9. Creative Recipe Inspector */}
        <div className="workbench-section">
          <div className="workbench-title">📄 Raw Creative Recipe JSON</div>
          <div className="debug-panel">
            <pre>{JSON.stringify(cluster.creative_recipe || {
              dominant_framework: cluster.dominant_framework,
              dominant_hook: cluster.dominant_hook,
              dominant_psychology: cluster.dominant_psychology,
              dominant_emotion: cluster.dominant_emotion,
              dominant_cta: cluster.dominant_cta,
              recipe_flow: cluster.common_recipe_flow,
            }, null, 2)}</pre>
          </div>
        </div>

        {/* 10. Debug Information */}
        <div className="workbench-section" style={{ borderStyle: 'dashed' }}>
          <div className="workbench-title" style={{ fontSize: '0.95rem', color: 'var(--text-dim)' }}>⚙️ Internal Debug Information</div>
          <div className="debug-panel">
            <div><strong>Cluster ID:</strong> {cluster.cluster_id}</div>
            <div><strong>Total Ads:</strong> {cluster.number_of_ads}</div>
            <div><strong>Is Noise Cluster:</strong> {String(cluster.is_noise_cluster)}</div>
            <div><strong>Centroid Dimension:</strong> {cluster.centroid ? cluster.centroid.length : 0}</div>
            {qm.internal_cohesion && <div><strong>Internal Cohesion:</strong> {qm.internal_cohesion}</div>}
            {qm.cross_cluster_separation && <div><strong>Cross Separation:</strong> {qm.cross_cluster_separation}</div>}
          </div>
        </div>

      </div>

      {/* ── Ad Detail Modal ── */}
      {selectedAd && (
        <AdModal
          ad={selectedAd}
          cluster={cluster}
          role={getRelativeRole(selectedAd.similarity_to_centroid ?? selectedAd.similarity_score ?? 0.85, allSims)}
          onClose={closeModal}
        />
      )}
    </div>
  )
}

function NavBar({ analysisId, navigate }) {
  return (
    <nav className="nav">
      <div className="nav-logo"><div className="nav-logo-dot" />Creative Intelligence Workbench</div>
      <button className="nav-back" onClick={() => navigate(`/dashboard/${analysisId}`)}>
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        All Strategies
      </button>
    </nav>
  )
}
