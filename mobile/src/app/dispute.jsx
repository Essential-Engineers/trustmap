// A business asks for a review of its number (POST /challenges). The review always ends.
import { useLocalSearchParams, useRouter } from 'expo-router'
import { useState } from 'react'
import { Pressable, TextInput, View } from 'react-native'
import { api } from '../lib/api'
import { useApp } from '../lib/state'
import IdField from '../ui/IdField'
import { Button, Icon, Screen, T } from '../ui/kit'
import { C, R } from '../ui/theme'

export default function Dispute() {
  const { t } = useApp()
  const router = useRouter()
  const params = useLocalSearchParams()
  const [value, setValue] = useState(params.value || '')
  const [type, setType] = useState(params.type || 'phone')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [proof, setProof] = useState('')
  const [state, setState] = useState({ busy: false, msg: null, ok: false })

  const send = async () => {
    setState({ busy: true, msg: null, ok: false })
    try {
      await api.dispute({ identifier_type: type, identifier_value: value.trim(), claimant_name: name.trim(), contact_email: email.trim(), proof_note: proof.trim() })
      setState({ busy: false, msg: 'disp.done', ok: true })
    } catch (e) {
      const msg = e.code === 'CHALLENGE_CLOSED' ? 'disp.closed' : e.code === 'INVALID_IDENTIFIER' ? 'check.invalid' : e.code === 'OFFLINE' ? 'err.offline' : 'err.generic'
      setState({ busy: false, msg, ok: false })
    }
  }

  const field = { backgroundColor: C.container, borderRadius: R.m, paddingHorizontal: 14, minHeight: 52, fontSize: 16, color: C.on }
  return (
    <Screen header={
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, paddingHorizontal: 8, paddingTop: 8 }}>
        <Pressable onPress={() => router.back()} style={{ padding: 8 }} accessibilityLabel={t('report.back')}><Icon name="back" /></Pressable>
        <T w={800} size={20} style={{ flex: 1 }}>{t('disp.title')}</T>
      </View>}>
      {state.ok ? (
        <View style={{ alignItems: 'center', gap: 14, paddingTop: 24 }}>
          <Icon name="clock" size={64} color={C.primary} />
          <T w={800} size={22} style={{ textAlign: 'center' }}>{t('disp.done')}</T>
          <Button title={t('home.check')} icon="search" onPress={() => router.replace({ pathname: '/check', params: { value: value.trim(), type } })} />
        </View>
      ) : (
        <>
          <T color={C.mute}>{t('disp.sub')}</T>
          <IdField value={value} type={type} onChange={(v, ty) => { setValue(v); setType(ty) }} />
          <T w={700}>{t('disp.name')}</T>
          <TextInput style={field} value={name} maxLength={200} onChangeText={setName} />
          <T w={700}>{t('disp.email')}</T>
          <TextInput style={field} value={email} maxLength={200} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" />
          <T w={700}>{t('disp.proof')}</T>
          <TextInput style={[field, { minHeight: 90, paddingTop: 12, textAlignVertical: 'top' }]} multiline value={proof} maxLength={2000} onChangeText={setProof} />
          {state.msg && <T w={700} color={C.scam}>{t(state.msg)}</T>}
          <Button title={t('disp.send')} big disabled={state.busy || !value.trim() || !name.trim()} onPress={send} />
        </>
      )}
    </Screen>
  )
}
