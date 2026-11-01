import {
  AnekDevanagari_400Regular, AnekDevanagari_500Medium, AnekDevanagari_600SemiBold, AnekDevanagari_700Bold,
  AnekDevanagari_800ExtraBold, useFonts,
} from '@expo-google-fonts/anek-devanagari'
import { Stack } from 'expo-router'
import { ShareIntentProvider } from 'expo-share-intent'
import * as SplashScreen from 'expo-splash-screen'
import { StatusBar } from 'expo-status-bar'
import { useEffect } from 'react'
import { View } from 'react-native'
import { SafeAreaProvider } from 'react-native-safe-area-context'
import { LangContext } from '../lib/i18n'
import { AppContext, useAppStateLoader } from '../lib/state'
import { Expired, Onboard } from '../ui/Gate'
import { C } from '../ui/theme'

SplashScreen.preventAutoHideAsync()

export { default as ErrorBoundary } from '../ui/Crash'

export default function RootLayout() {
  const [fonts] = useFonts({
    Anek400: AnekDevanagari_400Regular, Anek500: AnekDevanagari_500Medium, Anek600: AnekDevanagari_600SemiBold,
    Anek700: AnekDevanagari_700Bold, Anek800: AnekDevanagari_800ExtraBold,
  })
  const app = useAppStateLoader()
  const ready = fonts && app.ready
  useEffect(() => { if (ready) SplashScreen.hideAsync() }, [ready])
  if (!ready) return null

  return (
    <ShareIntentProvider options={{ resetOnBackground: true }}>
      <SafeAreaProvider>
        <AppContext.Provider value={app}>
          <LangContext.Provider value={{ lang: app.lang, t: app.t }}>
            <StatusBar style="dark" />
            <View style={{ flex: 1, backgroundColor: C.surface }}>
              <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: C.surface } }}>
                <Stack.Screen name="(tabs)" />
                <Stack.Screen name="shared" options={{ presentation: 'transparentModal', animation: 'slide_from_bottom' }} />
                <Stack.Screen name="area" options={{ animation: 'slide_from_right' }} />
                <Stack.Screen name="dispute" options={{ animation: 'slide_from_right' }} />
              </Stack>
              {(!app.hasLang || !app.pincode) && <Onboard />}
              {app.expired && <Expired />}
            </View>
          </LangContext.Provider>
        </AppContext.Provider>
      </SafeAreaProvider>
    </ShareIntentProvider>
  )
}
