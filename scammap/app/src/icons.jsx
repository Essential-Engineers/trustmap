// Simple line icons (24x24, currentColor). Icons carry the report flow for people who do not read.
const P = {
  phone: <><rect x="7" y="2.5" width="10" height="19" rx="2.5" /><path d="M11 18.5h2" /></>,
  message: <path d="M4 5h16v11H9l-5 4z" />,
  qr: <><rect x="3.5" y="3.5" width="6.5" height="6.5" rx="1" /><rect x="14" y="3.5" width="6.5" height="6.5" rx="1" /><rect x="3.5" y="14" width="6.5" height="6.5" rx="1" /><path d="M14 14h2.5v2.5H14zM18 18h2.5v2.5H18zM14 19.5h1M19.5 14v1" /></>,
  globe: <><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z" /></>,
  rupee: <><circle cx="12" cy="12" r="9" /><path d="M8.5 7.5h7M8.5 10.5h7M10 7.5c4 0 4 6-1.5 6l5 4" /></>,
  more: <><circle cx="6" cy="12" r="1.2" /><circle cx="12" cy="12" r="1.2" /><circle cx="18" cy="12" r="1.2" /></>,
  badge: <><path d="M12 3l8 3v6c0 5-3.4 8-8 9-4.6-1-8-4-8-9V6z" /><path d="M12 8.5l1.1 2.3 2.4.3-1.8 1.6.5 2.4-2.2-1.2-2.2 1.2.5-2.4-1.8-1.6 2.4-.3z" /></>,
  link: <><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1" /><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" /></>,
  chart: <><path d="M3.5 20.5h17" /><path d="M5 16l4.5-4.5 3.5 3.5 6-7" /><path d="M15 8h4v4" /></>,
  box: <><path d="M12 2.8l8 4.2v10l-8 4.2-8-4.2V7z" /><path d="M4 7l8 4.2L20 7M12 11.2v10" /></>,
  briefcase: <><rect x="3" y="7.5" width="18" height="12.5" rx="2" /><path d="M9 7.5V5.5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 5.5v2M3 13h18" /></>,
  gift: <><rect x="3.5" y="9" width="17" height="11.5" rx="1.5" /><path d="M2.5 9h19v-3h-19zM12 6v14.5M12 6C10 2.5 6.5 3.5 7.5 6M12 6c2-3.5 5.5-2.5 4.5 0" /></>,
  wallet: <><rect x="3" y="6" width="18" height="14" rx="2" /><path d="M16 13h2.5M3 9.5h18M6 6l9-3 1.5 3" /></>,
  bolt: <path d="M13 2.5L4.5 14H11l-1 7.5L19.5 10H13z" />,
  headset: <><path d="M4 14v-2a8 8 0 0 1 16 0v2" /><rect x="3" y="13" width="4" height="6" rx="1.5" /><rect x="17" y="13" width="4" height="6" rx="1.5" /><path d="M19 19c0 1.5-2 2.5-5 2.5" /></>,
  key: <><circle cx="8" cy="15" r="4.5" /><path d="M11.2 11.8L20 3M16.5 6.5l2.5 2.5M14 9l2 2" /></>,
  video: <><rect x="2.5" y="6" width="13" height="12" rx="2" /><path d="M15.5 10.5l6-3.5v10l-6-3.5z" /></>,
  search: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="M15.5 15.5l5 5" /></>,
  megaphone: <><path d="M3.5 10v4h3l8 4.5v-13L6.5 10z" /><path d="M18 9a4 4 0 0 1 0 6M6.5 14l1.5 6h2.5l-1-5.4" /></>,
  pin: <><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z" /><circle cx="12" cy="9.5" r="2.5" /></>,
  home: <><path d="M3.5 11L12 4l8.5 7" /><path d="M5.5 9.5V20h13V9.5" /></>,
  map: <><path d="M3 6.5l6-2.5 6 2.5 6-2.5v13.5l-6 2.5-6-2.5-6 2.5z" /><path d="M9 4v13.5M15 6.5V20" /></>,
  bell: <><path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z" /><path d="M10 20.5a2 2 0 0 0 4 0" /></>,
  warn: <><path d="M12 3.5l9.5 16.5h-19z" /><path d="M12 10v4.5M12 17.2v.3" /></>,
  check: <><circle cx="12" cy="12" r="9" /><path d="M7.5 12.3l3 3 6-6.3" /></>,
  shield: <><path d="M12 3l8 3v6c0 5-3.4 8-8 9-4.6-1-8-4-8-9V6z" /><path d="M8.5 12l2.5 2.5 4.5-5" /></>,
  question: <><circle cx="12" cy="12" r="9" /><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.6v.6M12 17v.3" /></>,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3.5 2" /></>,
  back: <path d="M15 5l-7 7 7 7" />,
  paste: <><rect x="5.5" y="4.5" width="13" height="16.5" rx="2" /><path d="M9 4.5V3h6v1.5M9 10h6M9 14h6" /></>,
  lang: <><path d="M3 5h10M8 3v2c0 4-2.5 7-5 8M5 8.5c1.5 2.5 4 4 6.5 4.5" /><path d="M13 21l4-10 4 10M14.5 17.5h5" /></>,
  camera: <><rect x="3" y="7" width="18" height="13" rx="2" /><path d="M8.5 7l1.5-2.5h4L15.5 7" /><circle cx="12" cy="13.5" r="3.5" /></>,
  close: <path d="M6 6l12 12M18 6L6 18" />,
  call: <path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z" />,
}

export function Icon({ name, size = 24, className = '', label }) {
  return (
    <svg
      className={`icon ${className}`}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.1"
      strokeLinecap="round"
      strokeLinejoin="round"
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      {P[name] || P.question}
    </svg>
  )
}

export const CHANNEL_ICON = {
  'Phone call': 'phone', 'SMS or WhatsApp': 'message', 'QR code': 'qr',
  'Fake website': 'globe', 'UPI request': 'rupee', 'Something else': 'more',
}
export const TYPE_ICON = {
  'digital-arrest': 'badge', 'fake-kyc-link': 'link', 'upi-refund-qr': 'qr', 'investment-group': 'chart',
  'courier-customs': 'box', 'job-offer': 'briefcase', 'lottery-prize': 'gift', 'loan-app-harassment': 'wallet',
  'electricity-disconnection': 'bolt', 'fake-customer-care': 'headset', 'otp-call': 'key', 'sextortion': 'video',
  other: 'question',
}

// Scene pictures for scam types (semi-abstract with an action cue, after Medhi et al.): ink outline,
// a soft fill (--tone) and an accent (--tone2). Read without reading; always shown with a label.
const S = { stroke: 'currentColor', strokeWidth: 2.5, strokeLinecap: 'round', strokeLinejoin: 'round' }
const PICS = {
  'digital-arrest': <><rect x="20" y="14" width="24" height="40" rx="4" fill="var(--tone)" {...S} /><path d="M14 14L32 4l18 10z" fill="currentColor" /><rect x="16" y="13" width="32" height="5" fill="currentColor" /><circle cx="32" cy="10" r="2.2" fill="var(--tone2)" /><path d="M26 34h12M26 40h8M50 30c4 3 4 9 0 12M54 26c7 5 7 15 0 20" fill="none" {...S} /></>,
  'courier-customs': <><path d="M8 18l22-10 22 10v26L30 54 8 44z" fill="var(--tone)" {...S} /><path d="M8 18l22 10 22-10M30 28v26" fill="none" {...S} /><path d="M19 13l22 10" stroke="currentColor" strokeWidth="4" /><circle cx="50" cy="40" r="11" fill="var(--tone2)" {...S} /><path d="M45.5 35h9M45.5 39h9M48 35c5 0 5 7 0 7l5 5" fill="none" {...S} strokeWidth="2" /></>,
  'upi-refund-qr': <><rect x="6" y="6" width="34" height="34" fill="var(--paper-pic)" {...S} /><path d="M11 11h9v9h-9zM26 11h9v9h-9zM11 26h9v9h-9zM26 26h4v4h-4zM31 31h4v4h-4z" fill="currentColor" /><circle cx="46" cy="40" r="13" fill="var(--tone2)" {...S} /><path d="M40 35h12M40 40h12M43 35c7 0 7 9 0 9l7 6M14 50c6 4 14 4 20-2M30 44l4 4-5 2" fill="none" {...S} /></>,
  'fake-kyc-link': <><rect x="4" y="10" width="40" height="28" rx="3" fill="var(--tone)" {...S} /><circle cx="15" cy="22" r="5" fill="currentColor" /><path d="M8 33c2-5 12-5 14 0M26 19h12M26 25h9" fill="none" {...S} /><path d="M40 44a6 6 0 0 1 0-8l5-5a6 6 0 0 1 8 8l-3 3M50 38a6 6 0 0 1 0 8l-5 5a6 6 0 0 1-8-8l3-3" fill="none" {...S} strokeWidth="3" /></>,
  'otp-call': <><rect x="8" y="6" width="24" height="44" rx="4" fill="var(--tone)" {...S} /><rect x="30" y="14" width="30" height="18" rx="4" fill="var(--paper-pic)" {...S} /><path d="M36 23h.01M42 23h.01M48 23h.01M54 23h.01" {...S} strokeWidth="4" /><path d="M36 32l-4 6 9-6" fill="var(--paper-pic)" {...S} /><circle cx="38" cy="45" r="5" fill="var(--tone2)" {...S} /><path d="M43 45h14M51 45v5M56 45v4" fill="none" {...S} /></>,
  'job-offer': <><rect x="6" y="18" width="38" height="28" rx="3" fill="var(--tone)" {...S} /><path d="M18 18v-6h14v6M6 30h38" fill="none" {...S} /><circle cx="50" cy="22" r="8" fill="var(--tone2)" {...S} /><circle cx="54" cy="36" r="8" fill="var(--tone2)" {...S} /><circle cx="48" cy="48" r="7" fill="var(--tone2)" {...S} /></>,
  'investment-group': <><path d="M4 8h40v26H18l-8 8v-8H4z" fill="var(--tone)" {...S} /><path d="M10 28l8-8 6 5 12-12M30 13h6v6" fill="none" {...S} /><ellipse cx="52" cy="48" rx="9" ry="3.5" fill="var(--tone2)" {...S} /><ellipse cx="52" cy="41" rx="9" ry="3.5" fill="var(--tone2)" {...S} /><ellipse cx="52" cy="34" rx="9" ry="3.5" fill="var(--tone2)" {...S} /></>,
  'lottery-prize': <><rect x="6" y="26" width="30" height="24" fill="var(--tone)" {...S} /><rect x="3" y="19" width="36" height="8" fill="var(--tone)" {...S} /><path d="M21 19v31M21 19c-3-8-12-8-10-2M21 19c3-8 12-8 10-2" fill="none" {...S} /><path d="M40 16l18 5-6 22-18-5z" fill="var(--tone2)" {...S} /><path d="M44 25h8M43.5 28.5h8M46 25c4 1 3 6-1 5l3 5" fill="none" {...S} strokeWidth="2" /></>,
  'loan-app-harassment': <><rect x="6" y="8" width="24" height="44" rx="4" fill="var(--tone)" {...S} /><path d="M12 22h12M12 28h8M12 34h10" fill="none" {...S} /><path d="M34 6h24v18H44l-6 6v-6h-4z" fill="var(--tone2)" {...S} /><path d="M44 11v6M49 11v6M44 20.5h.01M49 20.5h.01" {...S} strokeWidth="3" /><circle cx="46" cy="44" r="9" fill="var(--paper-pic)" {...S} /><path d="M42 40h8M42 43.5h8M44 40c4 0 4 6 0 6l4 4" fill="none" {...S} strokeWidth="2" /></>,
  'electricity-disconnection': <><path d="M22 6a14 14 0 0 1 8 25v7H14v-7A14 14 0 0 1 22 6z" fill="var(--tone2)" {...S} /><path d="M15 43h14M17 48h10M24 13l-5 9h7l-5 8" fill="none" {...S} /><path d="M36 22h24v18H48l-6 6v-6h-6z" fill="var(--tone)" {...S} /><path d="M42 28l12 6M54 28l-12 6" {...S} strokeWidth="3" /></>,
  'fake-customer-care': <><circle cx="22" cy="26" r="11" fill="var(--tone)" {...S} /><path d="M8 26a14 14 0 0 1 28 0" fill="none" {...S} /><rect x="5" y="24" width="6" height="10" rx="2" fill="currentColor" /><rect x="33" y="24" width="6" height="10" rx="2" fill="currentColor" /><path d="M10 52c2-8 22-8 24 0" fill="var(--tone)" {...S} /><rect x="40" y="14" width="20" height="16" rx="2" fill="var(--paper-pic)" {...S} /><path d="M46 34h8M50 30v4M47 18l6 4-3 1 2 3" fill="none" {...S} /><path d="M44 42l12 0" stroke="var(--tone2)" strokeWidth="5" strokeLinecap="round" /></>,
  'sextortion': <><rect x="4" y="12" width="40" height="32" rx="4" fill="var(--tone)" {...S} /><path d="M44 22l14-8v28l-14-8z" fill="var(--tone)" {...S} /><circle cx="24" cy="24" r="5" fill="currentColor" /><path d="M14 40c2-7 18-7 20 0" fill="currentColor" /><circle cx="12" cy="18" r="3" fill="var(--tone2)" /><path d="M40 52l4-8 4 8z" fill="var(--tone2)" {...S} strokeWidth="2" /></>,
  other: <><path d="M6 8h42v30H22l-10 10V38H6z" fill="var(--tone)" {...S} /><path d="M21 18a6 6 0 1 1 8 5.6c-1.4.6-2 1.6-2 3v1M27 32.5v.3" fill="none" {...S} strokeWidth="3" /></>,
}
const TONES = {
  'digital-arrest': ['#dfe3ea', '#f2b200'], 'courier-customs': ['#f1dcc0', '#ffffff'], 'upi-refund-qr': ['#ffffff', '#f2b200'],
  'fake-kyc-link': ['#dfe3ea', '#f2b200'], 'otp-call': ['#dfe3ea', '#f2b200'], 'job-offer': ['#f1dcc0', '#f2b200'],
  'investment-group': ['#d9eadf', '#f2b200'], 'lottery-prize': ['#f6d6d6', '#f2b200'], 'loan-app-harassment': ['#dfe3ea', '#f6d6d6'],
  'electricity-disconnection': ['#dfe3ea', '#f2b200'], 'fake-customer-care': ['#f1dcc0', '#c41e24'], 'sextortion': ['#dfe3ea', '#c41e24'],
  other: ['#dfe3ea', '#f2b200'],
}

export function Picture({ type, size = 64 }) {
  const [tone, tone2] = TONES[type] || TONES.other
  return (
    <svg className="pic-svg" width={size} height={(size * 56) / 64} viewBox="0 0 64 56" aria-hidden="true"
      style={{ '--tone': tone, '--tone2': tone2 }}>
      {PICS[type] || PICS.other}
    </svg>
  )
}

// Verdict signs: shape + colour + words (WCAG 1.4.1). Stop octagon, caution triangle, empty circle, shield.
export function Sign({ verdict, size = 64 }) {
  if (verdict === 'KNOWN_SCAM') {
    return (
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" className="sign">
        <polygon points="19,1 45,1 63,19 63,45 45,63 19,63 1,45 1,19" fill="#fff" />
        <polygon points="20.5,5 43.5,5 59,20.5 59,43.5 43.5,59 20.5,59 5,43.5 5,20.5" fill="var(--stop)" />
        <path d="M22 22l20 20M42 22L22 42" stroke="#fff" strokeWidth="6.5" strokeLinecap="round" />
      </svg>
    )
  }
  if (verdict === 'SUSPICIOUS') {
    return (
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" className="sign">
        <path d="M32 3L62 58H2z" fill="var(--caution)" stroke="#121417" strokeWidth="4" strokeLinejoin="round" />
        <path d="M32 22v17M32 47.5v.5" stroke="#121417" strokeWidth="6.5" strokeLinecap="round" />
      </svg>
    )
  }
  if (verdict === 'VERIFIED_BUSINESS') {
    return (
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" className="sign">
        <path d="M32 2l27 9v19c0 17-12 28-27 32C17 58 5 47 5 30V11z" fill="var(--safe)" stroke="#fff" strokeWidth="3.5" strokeLinejoin="round" />
        <path d="M19 32l9 9 17-19" stroke="#fff" strokeWidth="6.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  }
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" className="sign">
      <circle cx="32" cy="32" r="27" fill="none" stroke="var(--none)" strokeWidth="7" />
      <path d="M20 32h24" stroke="var(--none)" strokeWidth="7" strokeLinecap="round" />
    </svg>
  )
}
