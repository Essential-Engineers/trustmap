// One lookup result: the verdict shape springs in (with a matching vibration), then the number, what to do,
// the scam's picture and advice, why, and recent reports. Wording always says "reported", never "scam(mer)".
import * as Haptics from 'expo-haptics'
import { useRouter } from 'expo-router'
import { useEffect, useState } from 'react'
import { Linking, Platform, Pressable, Share, View } from 'react-native'
import { useT } from '../lib/i18n'
import { useApp } from '../lib/state'
import { timeAgo } from '../lib/util'
import { Button, Icon, Picture, Reveal, T, VerdictShape } from './kit'
import { C, R, V } from './theme'

export function verdictTitle(r, t) {
  const n = r.distinct_reporters
  return r.verdict === 'KNOWN_SCAM' ? t('verdict.KNOWN_SCAM', { n })
    : r.verdict === 'SUSPICIOUS' ? (n === 1 ? t('verdict.SUSPICIOUS.1') : t('verdict.SUSPICIOUS', { n }))
      : r.verdict === 'VERIFIED_BUSINESS' ? t('verdict.VERIFIED_BUSINESS', { name: r.verified_name || '' })
        : t('verdict.NO_REPORTS')
}

// English: the server's own sentence. Hindi: the same reason from its code.
function whyText(w, r, t, lang) {
  if (lang === 'en') return w.text
  let s = t(`why.${w.code}`, { count: r.report_count, distinct: r.distinct_reporters })
  if (w.code === 'COORDINATED' && w.signs?.length) s += ' ' + w.signs.map((c) => t(`sign.${c}`)).join(', ') + '।'
  return s
}

function feel(verdict) {
  const A = Haptics.AndroidHaptics
  const map = Platform.OS === 'android'
    ? { KNOWN_SCAM: A.Reject, SUSPICIOUS: A.Context_Click, VERIFIED_BUSINESS: A.Confirm }
    : null
  if (map) { if (map[verdict]) Haptics.performAndroidHapticsAsync(map[verdict]).catch(() => {}) }
  else if (verdict === 'KNOWN_SCAM') Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error).catch(() => {})
  else if (verdict === 'VERIFIED_BUSINESS') Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {})
}

export function Checking() {
  const { t } = useT()
  return (
    <View style={{ alignItems: 'center', gap: 12, paddingVertical: 24 }}>
      <Reveal verdict={null} size={96} />
      <T w={600} color={C.mute}>{t('app.checking')}…</T>
    </View>
  )
}

export default function Result({ r }) {
  const { t, lang, areas } = useApp()
  const router = useRouter()
  const [why, setWhy] = useState(false)
  const v = V[r.verdict]
  const warn = r.verdict === 'KNOWN_SCAM' || r.verdict === 'SUSPICIOUS'
  const scamType = r.scam_type || 'other'
  const under = r.dispute?.status === 'under_review'
  const areaName = (p) => areas.find((a) => a.pincode === p)?.locality || p
  const count = warn ? String(r.distinct_reporters) : null

  useEffect(() => { feel(r.verdict) }, [r.verdict, r.asked])

  const warnFamily = () => Share.share({
    message: t('app.warn.text', { value: r.display_value, n: r.distinct_reporters, type: t(`st.${scamType}`) }),
  }).catch(() => {})

  return (
    <View style={{ gap: 12 }}>
      <View style={{ backgroundColor: v.bg, borderRadius: R.xxl, padding: 20, alignItems: 'center', gap: 8 }}>
        <Reveal verdict={r.verdict} size={116} label={count} />
        <T w={800} size={26} color={v.on} style={{ textAlign: 'center', lineHeight: 30, marginTop: 4 }}>{verdictTitle(r, t)}</T>
        <T size={15} color={v.on} style={{ textAlign: 'center', opacity: 0.85 }}>{t(`verdict.${r.verdict}.sub`)}</T>
        {warn && <T w={600} size={15} color={v.on}>{t(`st.${scamType}`)}</T>}
      </View>

      <T w={700} size={24} style={{ textAlign: 'center', letterSpacing: 0.5 }} selectable>{r.display_value}</T>
      {under && <Pill icon="clock" text={t('dispute.badge')} />}
      {under && r.dispute.contested && <Pill icon="warn" text={t('dispute.contested')} color={C.warnC} />}

      <View style={{ flexDirection: 'row', gap: 8 }}>
        <Button title={t('result.call')} icon="call" color={warn ? C.scam : C.primary} style={{ flex: 1 }}
          onPress={() => Linking.openURL('tel:1930')} />
        {warn
          ? <Button title={t('app.warn')} icon="message" kind="tonal" style={{ flex: 1 }} onPress={warnFamily} />
          : r.verdict !== 'VERIFIED_BUSINESS' && <Button title={t('result.report')} icon="megaphone" kind="tonal" style={{ flex: 1 }}
            onPress={() => router.navigate({ pathname: '/report', params: { value: r.asked, type: r.type } })} />}
      </View>

      {warn && (
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <Pill icon="close" text={t('result.dont.pay')} color={C.scamC} flex />
          <Pill icon="close" text={t('result.dont.otp')} color={C.scamC} flex />
        </View>
      )}

      {warn && (
        <View style={{ flexDirection: 'row', gap: 12, backgroundColor: C.high, borderRadius: R.l, padding: 14, alignItems: 'flex-start' }}>
          <View style={{ backgroundColor: C.pc, borderRadius: R.m, padding: 6 }}><Picture type={scamType} size={54} /></View>
          <T size={15} style={{ flex: 1 }}><T w={700} size={15}>{t(`st.${scamType}`)}. </T>{t(`adv.${scamType}`)}</T>
        </View>
      )}
      {r.verdict === 'NO_REPORTS' && (
        <View style={{ backgroundColor: C.high, borderRadius: R.l, padding: 14 }}><T size={15}>{t('adv.other')}</T></View>
      )}

      <Pressable onPress={() => setWhy(!why)} style={{ backgroundColor: C.high, borderRadius: R.l, padding: 14, gap: 8 }}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
          <T w={700}>{t('result.why')}</T>
          <View style={{ transform: [{ rotate: why ? '90deg' : '-90deg' }] }}><Icon name="back" size={18} color={C.mute} /></View>
        </View>
        {why && r.why.map((w, i) => <T key={i} size={15} color={C.mute}>• {whyText(w, r, t, lang)}</T>)}
      </Pressable>

      {r.evidence?.length > 0 && (
        <View style={{ backgroundColor: C.high, borderRadius: R.l, padding: 14, gap: 8 }}>
          <T w={700}>{t('result.recent')}</T>
          {r.evidence.slice(0, 5).map((e, i) => (
            <T key={i} size={14} color={C.mute}>{t(`ch.${e.channel}`)} · {t(`st.${e.scam_type}`)} · {areaName(e.pincode)} · {timeAgo(e.occurred_at, t)}</T>
          ))}
        </View>
      )}

      {warn && !under && (
        <Pressable onPress={() => router.push({ pathname: '/dispute', params: { value: r.asked, type: r.type } })} style={{ padding: 8 }}>
          <T w={700} color={C.primary} style={{ textAlign: 'center' }}>{t('result.mine')}</T>
        </Pressable>
      )}
    </View>
  )
}

function Pill({ icon, text, color = C.container, flex }) {
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: color, borderRadius: R.m, paddingHorizontal: 12, paddingVertical: 10, flex: flex ? 1 : undefined }}>
      <Icon name={icon} size={16} color={C.on} stroke={2.6} />
      <T w={700} size={14} style={{ flexShrink: 1 }}>{text}</T>
    </View>
  )
}

// Compact row used for "everything in this message".
export function ResultRow({ r, onPress, on }) {
  const { t } = useT()
  return (
    <Pressable onPress={onPress} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: on ? C.pc : C.high, borderRadius: R.l, padding: 12 }}>
      <VerdictShape verdict={r.verdict} size={34} />
      <View style={{ flex: 1 }}>
        <T w={700} numberOfLines={1}>{r.display_value}</T>
        <T size={14} color={C.mute}>{verdictTitle(r, t)}</T>
      </View>
    </Pressable>
  )
}
