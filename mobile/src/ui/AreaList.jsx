// Pick an area from the server's list. No GPS: the phone's real location is never read or sent.
import { useMemo, useState } from 'react'
import { Pressable, TextInput, View } from 'react-native'
import { useT } from '../lib/i18n'
import { useApp } from '../lib/state'
import { Icon, s, T } from './kit'
import { C, R } from './theme'

// By default it sets the app's area; pass current/onSelect to pick an area for one report only.
export default function AreaList({ onPicked, current, onSelect }) {
  const { t } = useT()
  const app = useApp()
  const areas = app.areas
  const pincode = current ?? app.pincode
  const setPincode = onSelect ?? app.setPincode
  const [q, setQ] = useState('')
  const groups = useMemo(() => {
    const needle = q.trim().toLowerCase()
    const out = {}
    for (const a of areas) {
      if (needle && !`${a.locality} ${a.city} ${a.pincode}`.toLowerCase().includes(needle)) continue
      ;(out[a.city] ||= []).push(a)
    }
    return out
  }, [areas, q])

  return (
    <View style={{ gap: 12 }}>
      <T size={15} color={C.mute}>{t('area.why')}</T>
      <View style={[s.field, s.row]}>
        <Icon name="search" size={20} color={C.mute} />
        <TextInput style={{ flex: 1, fontSize: 17, color: C.on }} placeholder={t('area.search')} placeholderTextColor={C.mute}
          value={q} onChangeText={setQ} />
      </View>
      {areas.length === 0 && <T color={C.mute}>…</T>}
      {Object.entries(groups).map(([city, list]) => (
        <View key={city} style={{ gap: 8 }}>
          <T w={700} size={13} color={C.mute} style={{ letterSpacing: 1, textTransform: 'uppercase', marginTop: 6 }}>{city}</T>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            {list.map((a) => {
              const on = a.pincode === pincode
              return (
                <Pressable key={a.pincode} onPress={() => { setPincode(a.pincode); onPicked && onPicked() }}
                  style={{ width: '48.5%', borderRadius: R.m, padding: 12, backgroundColor: on ? C.pc : C.high, minHeight: 60 }}>
                  <T w={700} color={on ? C.onPc : C.on}>{a.locality}</T>
                  <T size={13} color={on ? C.onPc : C.mute}>{a.pincode}</T>
                </Pressable>
              )
            })}
          </View>
        </View>
      ))}
    </View>
  )
}
