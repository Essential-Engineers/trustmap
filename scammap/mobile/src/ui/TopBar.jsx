// App bar: brand, area (opens the area picker) and the language switch.
import { useRouter } from 'expo-router'
import { Pressable, View } from 'react-native'
import { useApp } from '../lib/state'
import { Icon, Shape, T } from './kit'
import { C, R } from './theme'

export default function TopBar({ title }) {
  const { area, pincode, lang, setLang } = useApp()
  const router = useRouter()
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 16, paddingTop: 8, paddingBottom: 4, gap: 8 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flexShrink: 1 }}>
        <Shape kind="clover" size={26} color={C.primary} />
        <T w={700} size={20} numberOfLines={1}>{title || 'TrustMap'}</T>
      </View>
      <View style={{ flexDirection: 'row', gap: 6 }}>
        <Pressable onPress={() => router.push('/area')} accessibilityRole="button"
          style={{ flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: C.container, borderRadius: R.full, paddingHorizontal: 12, minHeight: 36, maxWidth: 160 }}>
          <Icon name="pin" size={15} color={C.mute} />
          <T w={600} size={13} numberOfLines={1}>{area ? area.locality : pincode}</T>
        </Pressable>
        <Pressable onPress={() => setLang(lang === 'en' ? 'hi' : 'en')} accessibilityRole="button" accessibilityLabel="Language"
          style={{ backgroundColor: C.container, borderRadius: R.full, paddingHorizontal: 12, minHeight: 36, justifyContent: 'center' }}>
          <T w={700} size={14}>{lang === 'en' ? 'हिं' : 'EN'}</T>
        </Pressable>
      </View>
    </View>
  )
}
