import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, setExpiredHandler } from './api.js'
import { LangContext, translator } from './i18n.js'
import { Icon } from './icons.jsx'
import { store } from './util.js'
import AreaPicker from './screens/AreaPicker.jsx'
import Check from './screens/Check.jsx'
import Dispute from './screens/Dispute.jsx'
import Expired from './screens/Expired.jsx'
import Home from './screens/Home.jsx'
import MapScreen from './screens/MapScreen.jsx'
import Report from './screens/Report.jsx'

const TABS = [
  { id: 'home', icon: 'home' },
  { id: 'check', icon: 'search' },
  { id: 'report', icon: 'megaphone' },
  { id: 'map', icon: 'map' },
]

export default function App() {
  const [lang, setLang] = useState(() => store.get('tm_lang'))
  const [pincode, setPincode] = useState(() => store.get('tm_area'))
  const [areas, setAreas] = useState(() => store.get('tm_areas', []))
  const [screen, setScreen] = useState({ id: 'home' })
  const [picking, setPicking] = useState(false)
  const [expired, setExpired] = useState(false)
  const [refresh, setRefresh] = useState(0)

  const t = useMemo(() => translator(lang || 'en'), [lang])
  const area = areas.find((a) => a.pincode === pincode) || null

  useEffect(() => {
    setExpiredHandler(() => setExpired(true))
  }, [])

  const loadAreas = useCallback(() => {
    api.areas().then((d) => {
      setAreas(d.areas)
      store.set('tm_areas', d.areas)
    }).catch(() => {})
  }, [])
  useEffect(loadAreas, [loadAreas, refresh])

  // Licence expired: check every 15 s and come back by ourselves once it is renewed.
  useEffect(() => {
    if (!expired) return undefined
    const tick = () =>
      api.license().then((s) => {
        if (s.status === 'valid') {
          setExpired(false)
          setRefresh((n) => n + 1)
        }
      }).catch(() => {})
    const id = setInterval(tick, 15000)
    return () => clearInterval(id)
  }, [expired])

  const chooseLang = (l) => {
    setLang(l)
    store.set('tm_lang', l)
    document.documentElement.lang = l
  }
  const chooseArea = (p) => {
    setPincode(p)
    store.set('tm_area', p)
    setPicking(false)
  }
  const go = (id, params = {}) => {
    setScreen({ id, ...params })
    window.scrollTo(0, 0)
  }

  useEffect(() => {
    document.documentElement.lang = lang || 'en'
  }, [lang])

  const ctx = { lang: lang || 'en', t }

  if (expired) {
    return <LangContext.Provider value={ctx}><Expired /></LangContext.Provider>
  }
  if (!lang) {
    return (
      <LangContext.Provider value={ctx}>
        <div className="onboard">
          <div className="brand-big"><Icon name="shield" size={56} /><h1>TrustMap</h1><p>ट्रस्टमैप</p></div>
          <h2><Icon name="lang" /> Choose your language / अपनी भाषा चुनें</h2>
          <button className="big-choice" onClick={() => chooseLang('en')}>English</button>
          <button className="big-choice" onClick={() => chooseLang('hi')}>हिंदी</button>
        </div>
      </LangContext.Provider>
    )
  }
  if (!pincode || picking) {
    return (
      <LangContext.Provider value={ctx}>
        <AreaPicker areas={areas} current={pincode} onPick={chooseArea}
          onCancel={pincode ? () => setPicking(false) : null} />
      </LangContext.Provider>
    )
  }

  const common = { area, areas, go, refresh }
  return (
    <LangContext.Provider value={ctx}>
      <header className="top">
        <button className="brand" onClick={() => go('home')}><Icon name="shield" /> {t('app')}</button>
        <div className="top-actions">
          <button className="chip" onClick={() => setPicking(true)}>
            <Icon name="pin" size={18} /> {area ? area.locality : pincode}
          </button>
          <button className="chip" onClick={() => chooseLang(lang === 'en' ? 'hi' : 'en')} aria-label="Language">
            {lang === 'en' ? 'हिंदी' : 'EN'}
          </button>
        </div>
      </header>
      <main>
        {screen.id === 'home' && <Home {...common} />}
        {screen.id === 'check' && <Check {...common} initial={screen.value} initialType={screen.type} />}
        {screen.id === 'report' && <Report {...common} initial={screen.value} initialType={screen.type} />}
        {screen.id === 'map' && <MapScreen {...common} />}
        {screen.id === 'dispute' && <Dispute {...common} initial={screen.value} initialType={screen.type} />}
      </main>
      <nav className="tabs">
        {TABS.map((tab) => (
          <button key={tab.id} className={screen.id === tab.id ? 'on' : ''} onClick={() => go(tab.id)}>
            <Icon name={tab.icon} />
            <span>{t(`nav.${tab.id}`)}</span>
          </button>
        ))}
      </nav>
    </LangContext.Provider>
  )
}
