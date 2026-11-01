// Reads a pasted scam message on the phone: the numbers, UPI IDs, links and SMS senders in it, plus a
// guess at the channel and scam type. Pattern matching only; the message itself is never sent or stored.

const HINDI_DIGITS = /[०-९]/g
const toAscii = (s) => s.replace(HINDI_DIGITS, (d) => String(d.charCodeAt(0) - 0x0966))

const UPI_LINK = /upi:\/\/pay\?[^\s]*/gi
const URL = /\b(?:https?:\/\/|www\.)[^\s<>"']+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:in|com|net|org|co|info|xyz|top|site|online|link|app|ly|me|live|click|shop|vip|cc)(?:\/[^\s<>"']*)?/gi
const UPI = /\b[a-z0-9._-]{2,}@[a-z][a-z0-9]{1,}\b(?!\.[a-z])/gi
const EMAIL = /\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g
const SENDER = /\b[A-Z]{2}-[A-Z0-9]{6}(?:-[PSTG])?\b/g
const PHONE = /(?:\+91[\s-]?|\b0)?\b(?:[6-9]\d{4}[\s-]?\d{5}|1[89]00[\s-]?\d{3}[\s-]?\d{3,4}|1[89]00[\s-]?\d{4})\b|\b0\d{2,4}[\s-]?\d{6,8}\b/g

// Keywords per scam type (English, Hinglish, Hindi). The first type with a match wins, in this order.
const TYPE_WORDS = [
  ['digital-arrest', ['police', 'cbi', 'arrest', 'warrant', 'narcotic', 'money laundering', 'पुलिस', 'गिरफ्तार']],
  ['courier-customs', ['parcel', 'courier', 'customs', 'fedex', 'dhl', 'पार्सल', 'कूरियर']],
  ['fake-kyc-link', ['kyc', 'account will be blocked', 'account blocked', 'pan card', 'aadhaar update', 'केवाईसी']],
  ['upi-refund-qr', ['refund', 'scan', 'qr', 'collect request', 'cashback', 'रिफंड']],
  ['otp-call', ['otp', 'one time password', 'ओटीपी']],
  ['job-offer', ['part time', 'part-time', 'work from home', 'task', 'salary', 'job', 'नौकरी']],
  ['investment-group', ['invest', 'trading', 'stock', 'crypto', 'profit', 'ipo', 'निवेश']],
  ['lottery-prize', ['lottery', 'prize', 'winner', 'won', 'kbc', 'लॉटरी', 'इनाम']],
  ['electricity-disconnection', ['electricity', 'bijli', 'power will be', 'disconnect', 'बिजली']],
  ['loan-app-harassment', ['loan', 'emi', 'लोन']],
  ['fake-customer-care', ['customer care', 'helpline', 'anydesk', 'teamviewer', 'कस्टमर केयर']],
  ['sextortion', ['nude', 'video viral', 'obscene', 'blackmail']],
]

export function extractFromMessage(raw) {
  const text = toAscii(raw || '')
  const found = []
  const seen = new Set()
  const add = (type, value, at) => {
    const v = value.replace(/[.,;:!?)\]]+$/, '')
    const key = type + ':' + v.toLowerCase().replace(/[\s-]/g, '')
    if (v && !seen.has(key)) {
      seen.add(key)
      found.push({ type, value: v, at })
    }
  }
  let rest = text.replace(EMAIL, ' ')                        // an email address is neither a UPI ID nor a link
  for (const m of text.matchAll(UPI_LINK)) {                  // a payment link: its "pa" is the UPI ID
    const pa = /[?&]pa=([^&\s]+)/i.exec(m[0])
    if (pa) add('upi', decodeURIComponent(pa[1]), m.index)
    rest = rest.replace(m[0], ' ')
  }
  for (const m of rest.matchAll(URL)) add('url', m[0], m.index)
  const noUrls = rest.replace(URL, ' ')
  for (const m of noUrls.matchAll(UPI)) add('upi', m[0], m.index)
  for (const m of text.matchAll(SENDER)) add('sender_id', m[0], m.index)
  for (const m of noUrls.replace(UPI, ' ').matchAll(PHONE)) add('phone', m[0].trim(), m.index)
  found.sort((a, b) => a.at - b.at)

  const lower = text.toLowerCase()
  const scamType = (TYPE_WORDS.find(([, words]) => words.some((w) => lower.includes(w))) || [null])[0]
  const has = (t) => found.some((f) => f.type === t)
  const channel = /upi:\/\//i.test(text) ? 'UPI request'
    : /\bqr\b|क्यूआर/i.test(text) ? 'QR code'
      : (has('url') || has('sender_id') || found.length) ? 'SMS or WhatsApp' : null
  return { ids: found.map(({ type, value }) => ({ type, value })), channel, scamType }
}

// A message rather than a single identifier: long, with spaces, and not one identifier on its own.
export const looksLikeMessage = (s) => /\s/.test(s.trim()) && s.trim().length > 25
