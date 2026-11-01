// Small helpers: on-device storage, the anonymous reporter id, identifier detection, times.

const mem = {}
export const store = {
  get(key, fallback = null) {
    try {
      const v = localStorage.getItem(key)
      return v === null ? fallback : JSON.parse(v)
    } catch {
      return key in mem ? mem[key] : fallback
    }
  },
  set(key, value) {
    mem[key] = value
    try {
      localStorage.setItem(key, JSON.stringify(value))
    } catch {
      /* private mode: keep it in memory only */
    }
  },
}

// A random id made on this phone the first time the app opens. Not a login and not linked
// to a name or phone number; the server only ever stores a hash of it.
export function reporterId() {
  let id = store.get('tm_reporter')
  if (!id) {
    const bytes = new Uint8Array(8)
    crypto.getRandomValues(bytes)
    id = 'r_' + Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
    store.set('tm_reporter', id)
  }
  return id
}

export function newReportId() {
  const bytes = new Uint8Array(8)
  crypto.getRandomValues(bytes)
  return 'rep_' + Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
}

// Guess what was pasted: phone, upi, url or sender_id. The user can change it.
export function detectType(raw) {
  const s = (raw || '').trim()
  if (!s) return null
  if (/^https?:\/\//i.test(s)) return 'url'
  if (s.includes('@')) {
    const domain = s.split('@').pop()
    return /\.[a-z]{2,}$/i.test(domain) ? null : 'upi' // name@okaxis, not an email address
  }
  if (/^(tel:)?[+\d\u0966-\u096f][\d\u0966-\u096f\s\-().\u2013]{2,}$/i.test(s)) return 'phone' // also Hindi digits
  if (/^([a-z]{2}-)?[a-z0-9]{6}(-[pstg])?$/i.test(s) && /[a-z]/i.test(s)) return 'sender_id'
  if (/^[\w-]+(\.[\w-]+)+(\/\S*)?$/.test(s)) return 'url'
  return null
}

// ISO 8601 with the phone's own offset, e.g. 2026-10-27T18:21:04+05:30 (brief Appendix A, rule 1).
export function isoLocal(date) {
  const pad = (n) => String(Math.floor(Math.abs(n))).padStart(2, '0')
  const off = -date.getTimezoneOffset()
  const sign = off >= 0 ? '+' : '-'
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}` +
    `${sign}${pad(off / 60)}:${pad(off % 60)}`
  )
}

// "When did it happen?" choices, as minutes before now.
export const WHEN = [
  { key: 'now', minutes: 5 },
  { key: 'today', minutes: 180 },
  { key: 'yesterday', minutes: 60 * 24 },
  { key: 'week', minutes: 60 * 24 * 3 },
]

export function timeAgo(iso, t) {
  const mins = Math.max(0, (Date.now() - new Date(iso).getTime()) / 60000)
  if (mins < 60) return t('ago.minutes', { n: Math.max(1, Math.round(mins)) })
  if (mins < 60 * 24) return t('ago.hours', { n: Math.round(mins / 60) })
  return t('ago.days', { n: Math.round(mins / 60 / 24) })
}
