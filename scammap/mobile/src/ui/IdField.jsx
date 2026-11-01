// One box for a phone number, UPI ID, link or SMS sender. A whole pasted message is replaced by the first
// identifier found in it and the rest are offered as choices. The message itself never leaves the phone.
import * as Clipboard from 'expo-clipboard'
import { useState } from 'react'
import { Pressable, TextInput, View } from 'react-native'
import { extractFromMessage, looksLikeMessage } from '../lib/extract'
import { useT } from '../lib/i18n'
import { detectType } from '../lib/util'
import { Chip, Icon, s, T } from './kit'
import { C, R } from './theme'

const TYPES = ['phone', 'upi', 'url', 'sender_id']

export default function IdField({ value, type, onChange, onSubmit, onMessage, autoFocus, picks: initialPicks, showPicks = true }) {
  const { t } = useT()
  const [picks, setPicks] = useState(initialPicks || [])

  const set = (v, ty) => {
    if (ty === undefined && looksLikeMessage(v) && !detectType(v)) {
      const res = extractFromMessage(v)
      if (res.ids.length) {
        setPicks(res.ids.length > 1 ? res.ids : [])
        onMessage && onMessage(res)
        return onChange(res.ids[0].value, res.ids[0].type)
      }
    }
    onChange(v, ty === undefined ? detectType(v) || type || 'phone' : ty)
  }

  const paste = async () => {
    const text = await Clipboard.getStringAsync().catch(() => '')
    if (text && text.trim()) set(text.trim())
  }

  return (
    <View style={{ gap: 10 }}>
      <View style={[s.field, s.row, { paddingRight: 6 }]}>
        <Icon name="search" size={20} color={C.mute} />
        <TextInput style={{ flex: 1, fontSize: 18, color: C.on, minHeight: 52 }} value={value} autoFocus={autoFocus}
          onChangeText={(v) => set(v)} onSubmitEditing={onSubmit} returnKeyType="search" autoCapitalize="none" autoCorrect={false}
          keyboardType="default" placeholder={t('check.placeholder')} placeholderTextColor={C.mute} />
        <Pressable onPress={paste} accessibilityRole="button"
          style={{ flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: C.high, borderRadius: R.full, paddingHorizontal: 12, minHeight: 44 }}>
          <Icon name="paste" size={18} color={C.on} />
          <T w={700} size={14}>{t('check.paste')}</T>
        </Pressable>
      </View>
      {showPicks && picks.length > 1 && (
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
          <T size={14} color={C.mute}>{t('msg.found')}</T>
          {picks.map((p) => <Chip key={p.type + p.value} label={p.value} on={value === p.value} onPress={() => onChange(p.value, p.type)} />)}
        </View>
      )}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        {TYPES.map((ty) => <Chip key={ty} label={t(`check.type.${ty}`)} on={type === ty} onPress={() => set(value, ty)} />)}
      </View>
    </View>
  )
}
