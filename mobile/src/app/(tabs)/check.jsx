// Check: one box; a pasted message checks everything in it at once. Opened from Home with ?paste=<n>
// (read the clipboard), from a result with ?value=&type=, or from the search bar with ?focus=1.
import * as Clipboard from 'expo-clipboard'
import { useLocalSearchParams } from 'expo-router'
import { useEffect, useState } from 'react'
import { View } from 'react-native'
import { api } from '../../lib/api'
import { extractFromMessage } from '../../lib/extract'
import { useApp } from '../../lib/state'
import { detectType } from '../../lib/util'
import IdField from '../../ui/IdField'
import { Button, Screen, T } from '../../ui/kit'
import Result, { Checking, ResultRow } from '../../ui/Result'
import TopBar from '../../ui/TopBar'
import { C } from '../../ui/theme'

export default function Check() {
  const { t } = useApp()
  const params = useLocalSearchParams()
  const [value, setValue] = useState('')
  const [type, setType] = useState('phone')
  const [result, setResult] = useState(null)
  const [multi, setMulti] = useState([])
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const check = async (v = value, ty = type) => {
    if (!v.trim()) return
    setBusy(true); setError(null); setResult(null)
    try {
      setResult({ ...(await api.lookup(ty, v.trim())), asked: v.trim(), type: ty })
    } catch (e) {
      setError(e.status === 400 ? 'check.invalid' : e.code === 'OFFLINE' ? 'err.offline' : 'err.generic')
    } finally {
      setBusy(false)
    }
  }

  const checkAll = async ({ ids }) => {
    if (ids.length < 2) return setMulti([])
    const found = await Promise.all(ids.slice(0, 6).map((id) =>
      api.lookup(id.type, id.value).then((r) => ({ ...r, asked: id.value, type: id.type }), () => null)))
    setMulti(found.filter(Boolean))
  }

  const onMessage = (res) => { checkAll(res); check(res.ids[0].value, res.ids[0].type) }

  // Opened with a value (from a result or report) or asked to read the clipboard (Home's paste door).
  useEffect(() => {
    if (params.value) {
      const ty = params.type || detectType(params.value) || 'phone'
      setValue(params.value); setType(ty); setMulti([]); check(params.value, ty)
    }
  }, [params.value, params.type])

  useEffect(() => {
    if (!params.paste) return
    Clipboard.getStringAsync().then((text) => {
      const s = (text || '').trim()
      if (!s) return
      const res = extractFromMessage(s)
      if (res.ids.length) { setValue(res.ids[0].value); setType(res.ids[0].type); onMessage(res) }
      else { const ty = detectType(s) || 'phone'; setValue(s); setType(ty); setMulti([]); check(s, ty) }
    }).catch(() => {})
  }, [params.paste])

  return (
    <Screen header={<TopBar />}>
      <T w={800} size={28} style={{ lineHeight: 32 }}>{t('check.title')}</T>
      <IdField value={value} type={type} autoFocus={params.focus === '1'} showPicks={false}
        onChange={(v, ty) => { setValue(v); setType(ty); setResult(null); setMulti([]) }}
        onSubmit={() => check()} onMessage={onMessage} />
      <Button title={t('check.go')} icon="search" onPress={() => check()} disabled={busy || !value.trim()} big />
      {error && <T w={700} color={C.scam}>{t(error)}</T>}
      {multi.length > 1 && (
        <View style={{ gap: 8 }}>
          <T size={14} color={C.mute}>{t('msg.checked')}</T>
          {multi.map((m) => (
            <ResultRow key={m.type + m.asked} r={m} on={result?.asked === m.asked}
              onPress={() => { setValue(m.asked); setType(m.type); setResult(m) }} />
          ))}
        </View>
      )}
      {busy && <Checking />}
      {result && <Result r={result} />}
    </Screen>
  )
}
