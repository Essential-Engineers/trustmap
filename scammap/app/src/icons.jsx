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
      strokeWidth="1.8"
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
