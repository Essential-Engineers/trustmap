// A message shared from WhatsApp, SMS or any app: a sheet over the screen checks every number, UPI ID and
// link in it, then offers to report. The text stays on the phone and never becomes the report's note.
import { useRouter } from 'expo-router'
import { useShareIntentContext } from 'expo-share-intent'
import { useEffect, useState } from 'react'
import { Pressable, ScrollView, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { api } from '../lib/api'
import { extractFromMessage } from '../lib/extract'
import { useApp } from '../lib/state'
import { Button, T } from '../ui/kit'
import { Checking, ResultRow } from '../ui/Result'
import { C, R } from '../ui/theme'

export default function Shared() {
  const { t } = useApp()
  const router = useRouter()
  const ins = useSafeAreaInsets()
  const { shareIntent, resetShareIntent } = useShareIntentContext()
  const [found, setFound] = useState(null)
  const [results, setResults] = useState(null)
  const text = [shareIntent?.text, shareIntent?.webUrl].filter(Boolean).join(' ')

  useEffect(() => {
    if (!text) return
    const res = extractFromMessage(text)
    setFound(res)
    if (!res.ids.length) return setResults([])
    Promise.all(res.ids.slice(0, 6).map((id) =>
      api.lookup(id.type, id.value).then((r) => ({ ...r, asked: id.value, type: id.type }), () => null)))
      .then((x) => setResults(x.filter(Boolean)))
  }, [text])

  const close = () => { resetShareIntent(); router.canGoBack() ? router.back() : router.replace('/') }
  const report = () => {
    const first = found.ids[0]
    resetShareIntent()
    router.replace({ pathname: '/report', params: { value: first.value, type: first.type, channel: found.channel || '', scamType: found.scamType || '' } })
  }
  const open = (r) => { resetShareIntent(); router.replace({ pathname: '/check', params: { value: r.asked, type: r.type } }) }

  return (
    <View style={{ flex: 1, justifyContent: 'flex-end', backgroundColor: 'rgba(16,25,43,0.45)' }}>
      <Pressable style={{ flex: 1 }} onPress={close} accessibilityLabel={t('app.done')} />
      <View style={{ backgroundColor: C.high, borderTopLeftRadius: R.xl, borderTopRightRadius: R.xl, padding: 16, paddingBottom: ins.bottom + 16, gap: 12, maxHeight: '85%' }}>
        <View style={{ width: 36, height: 4, borderRadius: 2, backgroundColor: C.outline, alignSelf: 'center' }} />
        <T w={800} size={22}>{t('app.shared.title')}</T>
        <ScrollView contentContainerStyle={{ gap: 8 }}>
          {!text && <T color={C.mute}>{t('app.shared.none')}</T>}
          {text && results === null && <Checking />}
          {results && results.length === 0 && <T color={C.mute}>{t('app.shared.none')}</T>}
          {results && results.map((r) => <ResultRow key={r.type + r.asked} r={r} onPress={() => open(r)} />)}
          <T size={13} color={C.mute}>{t('msg.private')}</T>
        </ScrollView>
        <View style={{ flexDirection: 'row', gap: 8 }}>
          {found?.ids.length > 0 && <Button title={t('app.shared.report')} icon="megaphone" style={{ flex: 1 }} onPress={report} />}
          <Button title={t('app.done')} kind="tonal" style={{ flex: found?.ids.length ? 0 : 1, minWidth: 96 }} onPress={close} />
        </View>
      </View>
    </View>
  )
}
