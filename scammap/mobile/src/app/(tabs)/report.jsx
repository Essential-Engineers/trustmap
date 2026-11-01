// Report: four tap-first steps (how it reached you, what happened, which number, when and where).
// Details are optional. A message shared into the app arrives here already filled in.
import { useLocalSearchParams, useRouter } from 'expo-router'
import { useEffect, useState } from 'react'
import { BackHandler, Linking, Modal, Pressable, ScrollView, Switch, TextInput, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { api } from '../../lib/api'
import { CHANNELS, SCAM_TYPES } from '../../lib/i18n'
import { useApp } from '../../lib/state'
import { isoLocal, newReportId, reporterId, WHEN } from '../../lib/util'
import AreaList from '../../ui/AreaList'
import IdField from '../../ui/IdField'
import { Button, Icon, Picture, Screen, T } from '../../ui/kit'
import TopBar from '../../ui/TopBar'
import { C, R } from '../../ui/theme'

const CHANNEL_ICON = {
  'Phone call': 'phone', 'SMS or WhatsApp': 'message', 'QR code': 'qr',
  'Fake website': 'globe', 'UPI request': 'rupee', 'Something else': 'more',
}

export default function Report() {
  const { t, area, areas } = useApp()
  const params = useLocalSearchParams()
  const router = useRouter()
  const ins = useSafeAreaInsets()
  const [step, setStep] = useState(1)
  const [channel, setChannel] = useState(null)
  const [scamType, setScamType] = useState(null)
  const [value, setValue] = useState('')
  const [idType, setIdType] = useState('phone')
  const [when, setWhen] = useState('now')
  const [pincode, setPincode] = useState(area?.pincode)
  const [picking, setPicking] = useState(false)
  const [more, setMore] = useState(false)
  const [note, setNote] = useState('')
  const [shot, setShot] = useState(false)
  const [lost, setLost] = useState(false)
  const [amount, setAmount] = useState('')
  const [state, setState] = useState({ busy: false, error: null, done: null })

  useEffect(() => { if (!pincode && area) setPincode(area.pincode) }, [area, pincode])

  // Prefilled from a result ("report this") or from a shared message.
  useEffect(() => {
    if (!params.value) return
    setValue(params.value); setIdType(params.type || 'phone')
    if (params.channel) setChannel(params.channel)
    if (params.scamType) setScamType(params.scamType)
    setStep(!params.channel ? 1 : !params.scamType ? 2 : 3)
  }, [params.value, params.type, params.channel, params.scamType])

  // Android back goes to the previous step before leaving the screen.
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (step > 1 && !state.done) { setStep(step - 1); return true }
      return false
    })
    return () => sub.remove()
  }, [step, state.done])

  const send = async () => {
    const chosen = areas.find((a) => a.pincode === pincode) || area || { pincode, locality: '', city: '' }
    const now = new Date()
    const minutes = WHEN.find((w) => w.key === when).minutes
    const body = {
      report_id: newReportId(), occurred_at: isoLocal(new Date(now.getTime() - minutes * 60000)), reported_at: isoLocal(now),
      reporter_id: await reporterId(), channel, scam_type: scamType, identifier_type: idType, identifier_value: value.trim(),
      pincode: chosen.pincode, locality: chosen.locality, city: chosen.city, note: note.trim(), has_screenshot: shot,
      amount_lost_inr: lost ? Math.max(0, parseInt(amount, 10) || 0) : 0,
    }
    setState({ busy: true, error: null, done: null })
    try {
      await api.report(body)
      setState({ busy: false, error: null, done: 'report.done' })
    } catch (e) {
      if (e.status === 429) return setState({ busy: false, error: null, done: 'report.limit' })
      if (e.code === 'INVALID_IDENTIFIER') { setStep(3); return setState({ busy: false, error: 'check.invalid', done: null }) }
      setState({ busy: false, error: e.code === 'OFFLINE' ? 'err.offline' : 'err.generic', done: null })
    }
  }

  const reset = () => {
    setStep(1); setChannel(null); setScamType(null); setValue(''); setNote(''); setShot(false); setLost(false)
    setAmount(''); setMore(false); setWhen('now'); setState({ busy: false, error: null, done: null })
    router.setParams({ value: '', type: '', channel: '', scamType: '' })
  }

  if (state.done) {
    return (
      <Screen header={<TopBar />}>
        <View style={{ alignItems: 'center', gap: 14, paddingTop: 24 }}>
          <View style={{ width: 112, height: 112, borderRadius: 56, backgroundColor: C.safeC, alignItems: 'center', justifyContent: 'center' }}>
            <Icon name="check" size={64} color={C.safe} />
          </View>
          <T w={800} size={24} style={{ textAlign: 'center', lineHeight: 28 }}>{t(state.done)}</T>
          <T color={C.mute} style={{ textAlign: 'center' }}>{t('report.done.sub')}</T>
        </View>
        <Button title={t('home.check')} icon="search" big onPress={() => router.navigate({ pathname: '/check', params: { value: value.trim(), type: idType } })} />
        <Button title={t('report.again')} kind="tonal" onPress={reset} />
        <T color={C.mute} style={{ textAlign: 'center', marginTop: 8 }}>{t('report.help')}</T>
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <Button title={t('result.call')} icon="call" color={C.scam} style={{ flex: 1 }} onPress={() => Linking.openURL('tel:1930')} />
          <Button title={t('result.portal')} kind="tonal" style={{ flex: 1 }} onPress={() => Linking.openURL('https://cybercrime.gov.in')} />
        </View>
      </Screen>
    )
  }

  const chosenArea = areas.find((a) => a.pincode === pincode)
  return (
    <Screen header={<TopBar />}>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        {step > 1
          ? <Pressable onPress={() => setStep(step - 1)} accessibilityLabel={t('report.back')} style={{ padding: 6 }}><Icon name="back" /></Pressable>
          : <View />}
        <T w={600} color={C.mute}>{t('report.step', { n: step })}</T>
      </View>
      <View style={{ flexDirection: 'row', gap: 4 }}>
        {[1, 2, 3, 4].map((i) => <View key={i} style={{ flex: 1, height: 6, borderRadius: 3, backgroundColor: i <= step ? C.primary : C.container }} />)}
      </View>

      {step === 1 && (
        <>
          <T w={800} size={26}>{t('report.channel')}</T>
          <Grid cols={2}>
            {CHANNELS.map((c) => (
              <Tile key={c} on={channel === c} onPress={() => { setChannel(c); setStep(scamType ? 3 : 2) }}>
                <Icon name={CHANNEL_ICON[c]} size={32} color={channel === c ? C.onPc : C.primary} />
                <T w={700} size={16} color={channel === c ? C.onPc : C.on}>{t(`ch.${c}`)}</T>
              </Tile>
            ))}
          </Grid>
        </>
      )}

      {step === 2 && (
        <>
          <T w={800} size={26}>{t('report.type')}</T>
          <Grid cols={3}>
            {[...SCAM_TYPES, 'other'].map((x) => (
              <Tile key={x} on={scamType === x} compact onPress={() => { setScamType(x); setStep(3) }}>
                <Picture type={x} size={52} />
                <T w={700} size={13} color={scamType === x ? C.onPc : C.on} style={{ lineHeight: 16 }}>{t(`st.${x}`)}</T>
              </Tile>
            ))}
          </Grid>
        </>
      )}

      {step === 3 && (
        <>
          <T w={800} size={26}>{t('report.id')}</T>
          <IdField value={value} type={idType} autoFocus={!value}
            onChange={(v, ty) => { setValue(v); setIdType(ty); setState((x) => ({ ...x, error: null })) }}
            onSubmit={() => value.trim() && setStep(4)} />
          {state.error && <T w={700} color={C.scam}>{t(state.error)}</T>}
          <Button title={t('report.next')} big disabled={!value.trim()} onPress={() => setStep(4)} />
        </>
      )}

      {step === 4 && (
        <>
          <T w={800} size={26}>{t('report.when')}</T>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            {WHEN.map((w) => (
              <Pressable key={w.key} onPress={() => setWhen(w.key)}
                style={{ width: '48.5%', minHeight: 52, borderRadius: R.full, alignItems: 'center', justifyContent: 'center', flexDirection: 'row', gap: 6,
                  backgroundColor: when === w.key ? C.primary : C.container }}>
                <Icon name="clock" size={18} color={when === w.key ? '#fff' : C.on} />
                <T w={700} color={when === w.key ? '#fff' : C.on}>{t(`when.${w.key}`)}</T>
              </Pressable>
            ))}
          </View>
          <Pressable onPress={() => setPicking(true)} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: C.high, borderRadius: R.l, padding: 14 }}>
            <Icon name="pin" size={22} color={C.primary} />
            <View style={{ flex: 1 }}>
              <T size={13} color={C.mute}>{t('report.area')}</T>
              <T w={700}>{chosenArea ? `${chosenArea.locality}, ${chosenArea.city}` : pincode}</T>
            </View>
            <T w={700} color={C.primary}>{t('area.change')}</T>
          </Pressable>

          <Pressable onPress={() => setMore(!more)} style={{ paddingVertical: 6 }}>
            <T w={700} color={C.primary}>{more ? '−' : '+'} {t('report.more')}</T>
          </Pressable>
          {more && (
            <View style={{ gap: 10, backgroundColor: C.high, borderRadius: R.l, padding: 14 }}>
              <T w={700}>{t('report.note')}</T>
              <TextInput multiline maxLength={1000} value={note} onChangeText={setNote}
                style={{ minHeight: 90, backgroundColor: C.container, borderRadius: R.m, padding: 12, fontSize: 16, color: C.on, textAlignVertical: 'top' }} />
              <T size={13} color={C.mute}>{t('report.note.hint')}</T>
              <Toggle icon="camera" label={t('report.shot')} value={shot} onChange={setShot} />
              <Toggle icon="rupee" label={t('report.lost')} value={lost} onChange={setLost} />
              {lost && <TextInput keyboardType="number-pad" placeholder={t('report.amount')} placeholderTextColor={C.mute} value={amount}
                onChangeText={(x) => setAmount(x.replace(/\D/g, ''))}
                style={{ backgroundColor: C.container, borderRadius: R.full, paddingHorizontal: 16, minHeight: 50, fontSize: 16, color: C.on }} />}
            </View>
          )}
          {state.error && <T w={700} color={C.scam}>{t(state.error)}</T>}
          <Button title={t('report.send')} icon="megaphone" big disabled={state.busy} onPress={send} />
        </>
      )}

      <Modal visible={picking} animationType="slide" onRequestClose={() => setPicking(false)}>
        <View style={{ flex: 1, backgroundColor: C.surface, paddingTop: ins.top }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', padding: 16 }}>
            <T w={800} size={22}>{t('report.area')}</T>
            <Pressable onPress={() => setPicking(false)} style={{ padding: 6 }}><Icon name="close" /></Pressable>
          </View>
          <ScrollView contentContainerStyle={{ padding: 16, paddingTop: 0 }}>
            <AreaList current={pincode} onSelect={setPincode} onPicked={() => setPicking(false)} />
          </ScrollView>
        </View>
      </Modal>
    </Screen>
  )
}

function Grid({ cols, children }) {
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{[].concat(children).map((c, i) => (
    <View key={i} style={{ width: cols === 3 ? '31.8%' : '48.6%' }}>{c}</View>
  ))}</View>
}

function Tile({ on, onPress, compact, children }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: !!on }}
      style={({ pressed }) => [{ backgroundColor: on ? C.pc : C.high, borderRadius: R.l, padding: compact ? 8 : 14, gap: 8,
        minHeight: compact ? 112 : 108, justifyContent: 'space-between' }, pressed && { transform: [{ scale: 0.97 }] }]}>
      {children}
    </Pressable>
  )
}

function Toggle({ icon, label, value, onChange }) {
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 48 }}>
      <Icon name={icon} size={22} color={C.mute} />
      <T w={600} style={{ flex: 1 }}>{label}</T>
      <Switch value={value} onValueChange={onChange} trackColor={{ true: C.primary, false: C.outline }} thumbColor="#fff" />
    </View>
  )
}
