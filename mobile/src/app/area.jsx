// Change the area the app uses for alerts and the map.
import { useRouter } from 'expo-router'
import { Pressable, View } from 'react-native'
import { useApp } from '../lib/state'
import AreaList from '../ui/AreaList'
import { Icon, Screen, T } from '../ui/kit'

export default function Area() {
  const { t } = useApp()
  const router = useRouter()
  return (
    <Screen header={
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, paddingHorizontal: 8, paddingTop: 8 }}>
        <Pressable onPress={() => router.back()} style={{ padding: 8 }} accessibilityLabel={t('report.back')}><Icon name="back" /></Pressable>
        <T w={800} size={22}>{t('app.area.title')}</T>
      </View>}>
      <AreaList onPicked={() => router.back()} />
    </Screen>
  )
}
