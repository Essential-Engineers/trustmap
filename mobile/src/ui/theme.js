// "Expressive": Material 3 Expressive for TrustMap (docs/design/native-directions.html, direction B).
// Tonal blue for the interface; each verdict has its own colour family and its own shape.

export const C = {
  surface: '#F6F8FE',
  container: '#E2E8F8',
  high: '#FFFFFF',
  on: '#10192B',
  mute: '#4C5568',
  outline: '#C5CAD6',
  primary: '#1B5FC1',
  onPrimary: '#FFFFFF',
  pc: '#D7E3FF', // primary container
  onPc: '#0B2A5C',
  scam: '#C9252D',
  scamC: '#FFDAD6',
  onScamC: '#5C0B10',
  warn: '#F0B429',
  warnC: '#FFEFC7',
  onWarnC: '#4A3300',
  safe: '#1B7A43',
  safeC: '#D3F2DC',
  onSafeC: '#08361B',
  none: '#7B808A',
  noneC: '#E8EAF0',
  onNoneC: '#2B3140',
}

export const R = { s: 12, m: 16, l: 24, xl: 28, xxl: 36, full: 999 }

// Anek Devanagari (Ek Type) static weights, loaded in src/app/_layout.jsx.
export const F = { 400: 'Anek400', 500: 'Anek500', 600: 'Anek600', 700: 'Anek700', 800: 'Anek800' }

// Verdict to colours and shape.
export const V = {
  KNOWN_SCAM: { shape: 'cookie', fg: C.scam, bg: C.scamC, on: C.onScamC },
  SUSPICIOUS: { shape: 'soft', fg: C.warn, bg: C.warnC, on: C.onWarnC },
  NO_REPORTS: { shape: 'ring', fg: C.none, bg: C.noneC, on: C.onNoneC },
  VERIFIED_BUSINESS: { shape: 'clover', fg: C.safe, bg: C.safeC, on: C.onSafeC },
}

export const SEV = { CRIT: C.scam, HIGH: '#E0701B', MED: C.warn }
