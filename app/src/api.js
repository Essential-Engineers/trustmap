// Talks to the TrustMap server. Same origin when served by the TrustMap server;
// set VITE_API_BASE (e.g. https://<server>) at build time to host the website elsewhere.
const BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(status, code) {
    super(code)
    this.status = status
    this.code = code
  }
}

let onExpired = () => {}
export function setExpiredHandler(fn) {
  onExpired = fn
}

async function call(path, { method = 'GET', body } = {}) {
  let res
  try {
    res = await fetch(BASE + path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError(0, 'OFFLINE')
  }
  let data = null
  try {
    data = await res.json()
  } catch {
    data = null
  }
  if (res.status === 403 && data?.error === 'LICENSE_EXPIRED') {
    onExpired()
    throw new ApiError(403, 'LICENSE_EXPIRED')
  }
  if (!res.ok) throw new ApiError(res.status, data?.error || `HTTP_${res.status}`)
  return data
}

const q = (params) =>
  Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== null && v !== '')
    .map(([k, v]) => `${k}=${encodeURIComponent(v)}`)
    .join('&')

export const api = {
  lookup: (type, value) => call(`/lookup?${q({ type, value })}`),
  report: (body) => call('/reports', { method: 'POST', body }),
  map: (pincode, radiusKm) => call(`/map?${q({ days: 7, pincode, radius_km: radiusKm })}`),
  alerts: (pincode) => call(`/alerts?${q({ pincode })}`),
  areas: () => call('/areas'),
  dispute: (body) => call('/challenges', { method: 'POST', body }),
  license: () => call('/license'),
}
