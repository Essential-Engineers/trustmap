// Home: the search bar, two big doors (paste a message, report), what you just copied, local alerts,
// what is going around in your city, and the helpline. A message shared from another app opens "shared".
import * as Clipboard from 'expo-clipboard'
import { useFocusEffect, useRouter } from 'expo-router'
import { useShareIntentContext } from 'expo-share-intent'
import { useCallback, useEffect, useState } from 'react'
import { Linking, Pressable, View } from 'react-native'
import { api } from '../../lib/api'
import { useApp } from '../../lib/state'
import { usual } from '../../lib/util'
import { Icon, Picture, Screen, Shape, T } from '../../ui/kit'
import TopBar from '../../ui/TopBar'
import { C, R } from '../../ui/theme'

export default function Home() {
  const { t, area, areas, refresh } = useApp()
  const router = useRouter()
  const { hasShareIntent } = useShareIntentContext()
  const [alerts, setAlerts] = useState([])
  const [going, setGoing] = useState([])
  const [copied, setCopied] = useState(false)

  useEffect(() => { if (hasShareIntent) router.push('/shared') }, [hasShareIntent, router])

  useEffect(() => {
    if (!area) return
    api.alerts(area.pincode).then((d) => setAlerts(d.alerts)).catch(() => {})
    api.map(area.pincode, 40).then((d) => {
      const by = {}
      for (const c of d.clusters) by[c.top_scam_type] = (by[c.top_scam_type] || 0) + c.count
      setGoing(Object.entries(by).sort((a, b) => b[1] - a[1]).slice(0, 4))
    }).catch(() => {})
  }, [area, refresh])

  // Only asks whether something is copied (no read, no Android "pasted" notice) until the user taps.
  useFocusEffect(useCallback(() => {
    Clipboard.hasStringAsync().then(setCopied).catch(() => setCopied(false))
  }, []))

  const name = (p) => areas.find((a) => a.pincode === p)?.locality || p
  const alertText = (a) => a.type === 'SPIKE'
    ? t('alerts.SPIKE', { area: name(a.pincode), count: a.count, usual: usual(a.baseline_per_day, t) })
    : t('alerts.NEW_TYPE', { area: name(a.pincode), type: t(`st.${a.scam_type}`) })

  return (
    <Screen header={<TopBar />}>
      <Pressable onPress={() => router.navigate({ pathname: '/check', params: { focus: '1' } })} accessibilityRole="search"
        style={{ backgroundColor: C.container, borderRadius: R.full, minHeight: 58, paddingHorizontal: 20, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <Icon name="search" size={22} color={C.mute} />
        <T size={17} color={C.mute}>{t('app.search')}</T>
      </Pressable>

      {copied && (
        <Pressable onPress={() => router.navigate({ pathname: '/check', params: { paste: String(Date.now()) } })}
          style={{ flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: C.pc, borderRadius: R.l, padding: 14 }}>
          <Icon name="paste" size={22} color={C.onPc} />
          <T w={700} color={C.onPc} style={{ flex: 1 }}>{t('msg.paste')}</T>
          <T w={700} color={C.primary}>{t('app.clip.go')}</T>
        </Pressable>
      )}

      <View style={{ flexDirection: 'row', gap: 10 }}>
        <Door bg={C.primary} fg="#fff" icon="paste" title={t('app.paste.tile')} sub={t('app.paste.tile.sub')}
          onPress={() => router.navigate({ pathname: '/check', params: { paste: String(Date.now()) } })} />
        <Door bg={C.pc} fg={C.onPc} icon="megaphone" title={t('home.report')} sub={t('home.report.sub')} cut
          onPress={() => router.navigate('/report')} />
      </View>

      {alerts.map((a, i) => (
        <Pressable key={i} onPress={() => router.navigate('/map')}
          style={{ flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: C.high, borderRadius: R.l, padding: 14 }}>
          <Shape kind="cookie" size={40} color={C.warn} />
          <T w={600} size={15} style={{ flex: 1 }}>{alertText(a)}</T>
        </Pressable>
      ))}

      {going.length > 0 && (
        <View style={{ gap: 8 }}>
          <T w={700} size={17} style={{ marginTop: 4 }}>{t('app.going')}</T>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            {going.map(([type, n]) => (
              <Pressable key={type} onPress={() => router.navigate('/map')}
                style={{ flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: C.high, borderRadius: R.full, paddingLeft: 6, paddingRight: 14, paddingVertical: 4 }}>
                <Picture type={type} size={34} />
                <T w={600} size={14}>{t(`st.${type}`)} · {n}</T>
              </Pressable>
            ))}
          </View>
        </View>
      )}

      <Pressable onPress={() => Linking.openURL('tel:1930')} accessibilityRole="button"
        style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', backgroundColor: C.scamC, borderRadius: R.l, padding: 16, marginTop: 4 }}>
        <View style={{ flex: 1 }}>
          <T w={700} color={C.onScamC}>{t('home.help')}</T>
          <T size={14} color={C.onScamC}>{t('home.help.sub')}</T>
        </View>
        <T w={800} size={38} color={C.scam} style={{ lineHeight: 42 }}>1930</T>
      </Pressable>
    </Screen>
  )
}

function Door({ bg, fg, icon, title, sub, onPress, cut }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button"
      style={({ pressed }) => [{ flex: 1, minHeight: 158, backgroundColor: bg, padding: 16, justifyContent: 'space-between',
        borderRadius: R.xl, borderBottomLeftRadius: cut ? 64 : R.xl }, pressed && { transform: [{ scale: 0.98 }] }]}>
      <Icon name={icon} size={30} color={fg} />
      <View>
        <T w={800} size={21} color={fg} style={{ lineHeight: 24 }}>{title}</T>
        <T size={13} color={fg} style={{ opacity: 0.85, marginTop: 2 }}>{sub}</T>
      </View>
    </Pressable>
  )
}
