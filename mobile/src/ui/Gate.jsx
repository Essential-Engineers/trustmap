// Full-screen layers over the app: first run (language, then area) and licence expired.
import { useEffect, useRef } from 'react'
import { Animated, Pressable, ScrollView, StyleSheet, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { useT } from '../lib/i18n'
import { useApp } from '../lib/state'
import AreaList from './AreaList'
import { Shape, T, VerdictShape } from './kit'
import { C, R } from './theme'

export function Onboard() {
  const { hasLang, setLang } = useApp()
  const { t } = useT()
  const ins = useSafeAreaInsets()
  return (
    <View style={[StyleSheet.absoluteFill, { backgroundColor: C.surface, paddingTop: ins.top + 16 }]}>
      <ScrollView contentContainerStyle={{ padding: 20, gap: 16, paddingBottom: 40 }}>
        <View style={{ flexDirection: 'row', gap: 10 }}>
          {['KNOWN_SCAM', 'SUSPICIOUS', 'NO_REPORTS', 'VERIFIED_BUSINESS'].map((v) => <VerdictShape key={v} verdict={v} size={40} />)}
        </View>
        <T w={800} size={44} style={{ lineHeight: 48 }}>TrustMap</T>
        {!hasLang ? (
          <>
            <T size={18} color={C.mute}>Check before you pay. Warn people near you.{'\n'}पैसे देने से पहले जाँचें।</T>
            <T w={700} size={18} style={{ marginTop: 24 }}>Choose your language / अपनी भाषा चुनें</T>
            <View style={{ flexDirection: 'row', gap: 10 }}>
              <Pressable onPress={() => setLang('hi')} style={[st.lang, { backgroundColor: C.primary }]}><T w={700} size={26} color="#fff">हिंदी</T></Pressable>
              <Pressable onPress={() => setLang('en')} style={[st.lang, { backgroundColor: C.pc }]}><T w={700} size={26} color={C.onPc}>English</T></Pressable>
            </View>
          </>
        ) : (
          <>
            <T w={700} size={24}>{t('area.pick')}</T>
            <AreaList />
          </>
        )}
      </ScrollView>
    </View>
  )
}

export function Expired() {
  const { t } = useT()
  const spin = useRef(new Animated.Value(0)).current
  useEffect(() => {
    const loop = Animated.loop(Animated.timing(spin, { toValue: 1, duration: 6000, useNativeDriver: true }))
    loop.start()
    return () => loop.stop()
  }, [spin])
  const rotate = spin.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] })
  return (
    <View style={[StyleSheet.absoluteFill, { backgroundColor: C.on, padding: 28, justifyContent: 'center', gap: 14 }]} accessibilityRole="alert">
      <Animated.View style={{ transform: [{ rotate }] }}><Shape kind="soft" size={88} color={C.warn} /></Animated.View>
      <T w={800} size={40} color="#fff" style={{ lineHeight: 44 }}>{t('expired.title')}</T>
      <T w={600} size={20} color="#fff">{t('expired.sub')}</T>
      <T size={16} color="rgba(255,255,255,0.7)">{t('expired.wait')}</T>
    </View>
  )
}

const st = StyleSheet.create({
  lang: { flex: 1, borderRadius: R.xl, paddingVertical: 26, alignItems: 'center' },
})
