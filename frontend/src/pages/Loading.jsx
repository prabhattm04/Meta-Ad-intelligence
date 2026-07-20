import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api/client'

const STEPS = [
  'Searching Ads',
  'Analyzing Creatives',
  'Finding Similar Ads',
  'Grouping Strategies',
  'Preparing Results',
]

export default function Loading() {
  const location = useLocation()
  const navigate = useNavigate()
  const [error, setError] = useState(null)
  const [currentStep, setCurrentStep] = useState(0)  // 0-indexed active step

  const brands = location.state?.brands || []
  const maxAds = location.state?.maxAds ?? 5

  // Redirect if no brands provided
  useEffect(() => {
    if (!brands.length) navigate('/')
  }, [brands, navigate])

  // Step advancement timer (cosmetic — backend runs in background)
  useEffect(() => {
    if (!brands.length) return
    const perBrand = maxAds * 1500   // ~1.5s per ad for extraction
    const timings = [
      8000,                          // Step 1→2: scraper done (~8s)
      8000 + perBrand * brands.length,  // Step 2→3: extraction done
      8000 + perBrand * brands.length + 3000, // Step 3→4: embedding done
      8000 + perBrand * brands.length + 5000, // Step 4→5: clustering done
    ]
    const timers = timings.map((ms, i) =>
      setTimeout(() => setCurrentStep(i + 1), ms)
    )
    return () => timers.forEach(clearTimeout)
  }, [brands, maxAds])

  // Fire the actual API request
  useEffect(() => {
    if (!brands.length) return

    api.analyzeBrands(brands, maxAds)
      .then(result => {
        if (result.analysis_id) {
          navigate(`/dashboard/${result.analysis_id}`)
        } else {
          setError('Analysis did not return an ID.')
        }
      })
      .catch(err => {
        setError(err.message || 'An error occurred during analysis.')
      })
  }, [brands, maxAds, navigate])

  if (error) {
    return (
      <div className="page">
        <nav className="nav">
          <div className="nav-logo"><div className="nav-logo-dot" />Creative Intelligence</div>
        </nav>
        <div className="error-state">
          <div className="error-icon">⚠️</div>
          <h2>Analysis Failed</h2>
          <p className="error-message" style={{ color: '#f87171' }}>{error}</p>
          <p className="error-message" style={{ fontSize: '0.82rem', marginTop: '0.25rem' }}>
            This can happen due to Meta Library rate-limits, an invalid brand name, or Gemini API quota. Please try again.
          </p>
          <button className="btn-retry" onClick={() => navigate('/')}>← Go Back</button>
        </div>
      </div>
    )
  }

  const brandLabel = brands.slice(0, 3).join(', ') + (brands.length > 3 ? ` +${brands.length - 3} more` : '')

  return (
    <div className="page">
      <nav className="nav">
        <div className="nav-logo"><div className="nav-logo-dot" />Creative Intelligence</div>
      </nav>

      <div className="loading-page">
        <div className="loading-brain">🧠</div>

        <div>
          <div className="loading-title">Analyzing Advertisements</div>
          <div className="loading-brands-tag">{brandLabel}</div>
        </div>

        <div className="loading-steps">
          {STEPS.map((label, i) => {
            const status = i < currentStep ? 'done' : i === currentStep ? 'active' : 'pending'
            return (
              <div key={i} className={`loading-step ${status}`}>
                <div className="loading-step-icon">
                  {status === 'active' && <div className="step-spinner" />}
                  {status === 'done' && '✓'}
                  {status === 'pending' && <span style={{ fontSize: '0.7rem' }}>{i + 1}</span>}
                </div>
                <span className="loading-step-text">{label}</span>
              </div>
            )
          })}
        </div>

        <p className="loading-note">
          This takes 20–90 seconds depending on the number of brands and ads. Keep this tab open.
        </p>
      </div>
    </div>
  )
}
