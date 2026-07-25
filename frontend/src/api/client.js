const BASE = '/api'

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    const text = await res.text()
    try {
      const errJson = JSON.parse(text)
      if (errJson.detail) throw new Error(errJson.detail)
    } catch (e) {
      if (e.message && !e.message.startsWith('API ')) throw e
    }
    throw new Error(`API ${res.status}: ${text}`)
  }
  return res.json()
}

export const api = {
  getBrands: () => request('/brands'),
  startAnalysis: (brands) =>
    request('/analyze', { method: 'POST', body: JSON.stringify({ brands }) }),
  analyzeBrand: (brand, maxAds = 5) =>
    request('/analyze/brand', { method: 'POST', body: JSON.stringify({ brand, max_ads: maxAds }) }),
  analyzeBrands: (brands, maxAds = 5) =>
    request('/analyze/brands', { method: 'POST', body: JSON.stringify({ brands, max_ads: maxAds }) }),
  getAnalysis: (id) => request(`/analysis/${id}`),
  getDashboard: (id) => request(`/analysis/${id}/dashboard`),
  getStrategies: (id) => request(`/analysis/${id}/strategies`),
  getClusters: (id) => request(`/analysis/${id}/clusters`),
  getPlaybook: (id) => request(`/analysis/${id}/playbook`),
  getSimilar: (id, adId, k = 10) =>
    request(`/analysis/${id}/similar/${adId}?k=${k}`),
}

/**
 * Convert an absolute local path to a proxied /api/thumbnail URL
 */
export function thumbnailUrl(path) {
  if (!path) return null
  return `/api/thumbnail?path=${encodeURIComponent(path)}`
}
