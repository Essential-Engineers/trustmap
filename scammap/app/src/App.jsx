import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, setExpiredHandler } from './api.js'
import { LangContext, translator } from './i18n.js'
import { Icon, Sign } from './icons.jsx'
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
          <div className="signs" aria-hidden="true">
            {['KNOWN_SCAM', 'SUSPICIOUS', 'NO_REPORTS', 'VERIFIED_BUSINESS'].map((v) => <Sign key={v} verdict={v} size={44} />)}
          </div>
          <h1 className="wordmark">TRUSTMAP<span>ट्रस्टमैप</span></h1>
          <p className="onboard-sub">Check before you pay. Warn people near you.<br />पैसे देने से पहले जाँचें।</p>
          <h2 className="lang-q"><Icon name="lang" /> Choose your language / अपनी भाषा चुनें</h2>
          <div className="lang-pick">
            <button className="big-choice" onClick={() => chooseLang('hi')} lang="hi">हिंदी</button>
            <button className="big-choice" onClick={() => chooseLang('en')}>English</button>
          </div>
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
        <button className="brand" onClick={() => go('home')} aria-label={t('app')}><i aria-hidden="true" />TRUSTMAP</button>
        <div className="top-actions">
          <button className="top-btn" onClick={() => setPicking(true)}>
            <Icon name="pin" size={16} /> {area ? area.locality : pincode}
          </button>
          <div className="lang-toggle" role="group" aria-label="Language">
            <button className={lang === 'en' ? 'on' : ''} onClick={() => chooseLang('en')}>EN</button>
            <button className={lang === 'hi' ? 'on' : ''} onClick={() => chooseLang('hi')} lang="hi">हिं</button>
          </div>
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
            <Icon name={tab.icon} size={22} />
            <span>{t(`nav.${tab.id}`)}</span>
          </button>
        ))}
      </nav>
    </LangContext.Provider>
  )
}
