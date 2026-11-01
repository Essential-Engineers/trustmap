// App-wide state: language, area, the area list, licence-expired flag. Kept on the phone with AsyncStorage.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, setExpiredHandler } from './api'
import { translator } from './i18n'
import { store } from './util'

export const AppContext = createContext(null)
export const useApp = () => useContext(AppContext)

export function useAppStateLoader() {
  const [ready, setReady] = useState(false)
  const [lang, setLangState] = useState(null)
  const [pincode, setPincodeState] = useState(null)
  const [areas, setAreas] = useState([])
  const [expired, setExpired] = useState(false)
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    ;(async () => {
      setLangState(await store.get('tm_lang'))
      setPincodeState(await store.get('tm_area'))
      setAreas(await store.get('tm_areas', []))
      setReady(true)
    })()
    setExpiredHandler(() => setExpired(true))
  }, [])

  const loadAreas = useCallback(() => {
    api.areas().then((d) => { setAreas(d.areas); store.set('tm_areas', d.areas) }).catch(() => {})
  }, [])
  useEffect(loadAreas, [loadAreas, refresh])

  // Licence expired: check every 15 s and come back by ourselves once it is renewed.
  useEffect(() => {
    if (!expired) return undefined
    const id = setInterval(() => {
      api.license().then((x) => { if (x.status === 'valid') { setExpired(false); setRefresh((n) => n + 1) } }).catch(() => {})
    }, 15000)
    return () => clearInterval(id)
  }, [expired])

  const setLang = (l) => { setLangState(l); store.set('tm_lang', l) }
  const setPincode = (p) => { setPincodeState(p); store.set('tm_area', p) }
  const t = useMemo(() => translator(lang || 'en'), [lang])
  const area = areas.find((a) => a.pincode === pincode) || null

  return { ready, lang: lang || 'en', hasLang: !!lang, setLang, pincode, setPincode, area, areas, expired, refresh, t }
}
