import { Tabs } from 'expo-router'
import { Pressable, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { useT } from '../../lib/i18n'
import { Icon, T } from '../../ui/kit'
import { C, R } from '../../ui/theme'

export { default as ErrorBoundary } from '../../ui/Crash'

const TABS = [
  { name: 'index', icon: 'home', label: 'nav.home' },
  { name: 'check', icon: 'search', label: 'nav.check' },
  { name: 'report', icon: 'megaphone', label: 'nav.report' },
  { name: 'map', icon: 'map', label: 'nav.map' },
]

// Material 3 navigation bar: the active icon sits in a tonal pill.
// Expo Router 58 passes navigateToTab(routeKey) to a custom tab bar; there is no navigation prop.
function NavBar({ state, navigateToTab }) {
  const { t } = useT()
  const ins = useSafeAreaInsets()
  return (
    <View style={{ flexDirection: 'row', backgroundColor: C.container, paddingTop: 10, paddingBottom: ins.bottom + 10 }}>
      {state.routes.map((route, i) => {
        const tab = TABS.find((x) => x.name === route.name)
        if (!tab) return null
        const on = state.index === i
        return (
          <Pressable key={route.key} accessibilityRole="tab" accessibilityState={{ selected: on }} style={{ flex: 1, alignItems: 'center', gap: 4 }}
            onPress={() => { if (!on) navigateToTab(route.key) }}>
            <View style={{ backgroundColor: on ? C.pc : 'transparent', borderRadius: R.full, paddingHorizontal: 20, paddingVertical: 4 }}>
              <Icon name={tab.icon} size={22} color={on ? C.onPc : C.mute} />
            </View>
            <T w={on ? 700 : 500} size={12} color={on ? C.on : C.mute}>{t(tab.label)}</T>
          </Pressable>
        )
      })}
    </View>
  )
}

export default function TabsLayout() {
  return (
    <Tabs tabBar={(props) => <NavBar {...props} />} screenOptions={{ headerShown: false, sceneStyle: { backgroundColor: C.surface } }}>
      {TABS.map((x) => <Tabs.Screen key={x.name} name={x.name} />)}
    </Tabs>
  )
}
