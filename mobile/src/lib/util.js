// On-phone storage, the anonymous reporter id, identifier detection and times (ported from the website's util.js).
import AsyncStorage from '@react-native-async-storage/async-storage'
import * as Crypto from 'expo-crypto'

export const store = {
  async get(key, fallback = null) {
    try {
      const v = await AsyncStorage.getItem(key)
      return v === null ? fallback : JSON.parse(v)
    } catch {
      return fallback
    }
  },
  async set(key, value) {
    try {
      await AsyncStorage.setItem(key, JSON.stringify(value))
    } catch {
      /* storage full or unavailable: keep going without it */
    }
  },
}

const hex = (n) => Array.from(Crypto.getRandomBytes(n), (b) => b.toString(16).padStart(2, '0')).join('')

// A random id made on this phone the first time it is needed. Not a login and not linked
// to a name or phone number; the server only ever stores a hash of it.
let cachedReporter = null
export async function reporterId() {
  if (cachedReporter) return cachedReporter
  let id = await store.get('tm_reporter')
  if (!id) {
    id = 'r_' + hex(8)
    await store.set('tm_reporter', id)
  }
  cachedReporter = id
  return id
}

export const newReportId = () => 'rep_' + hex(8)

// Guess what was typed or pasted: phone, upi, url or sender_id. The user can change it.
export function detectType(raw) {
  const s = (raw || '').trim()
  if (!s) return null
  if (/^https?:\/\//i.test(s)) return 'url'
  if (s.includes('@')) {
    const domain = s.split('@').pop()
    return /\.[a-z]{2,}$/i.test(domain) ? null : 'upi'
  }
  if (/^(tel:)?[+\d०-९][\d०-९\s\-().–]{2,}$/i.test(s)) return 'phone'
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

// "Usually 1 a week", never "0.14 a day".
export function usual(b, t) {
  if (b >= 1) return t('alerts.usual.day', { n: Math.round(b) })
  if (b * 7 >= 0.5) return t('alerts.usual.week', { n: Math.max(1, Math.round(b * 7)) })
  return t('alerts.usual.none')
}
