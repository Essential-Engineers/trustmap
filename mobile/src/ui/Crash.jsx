// Shown instead of closing the app when a screen throws. Plain components only (no app context or fonts),
// because it may render outside the providers. The message and stack help us find the bug.
import { Pressable, ScrollView, Text, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { C } from './theme'

export default function Crash({ error, retry }) {
  const ins = useSafeAreaInsets()
  const stack = String(error?.stack || '').split('\n').slice(0, 12).join('\n')
  return (
    <View style={{ flex: 1, backgroundColor: C.surface, paddingTop: ins.top + 16, paddingHorizontal: 16 }}>
      <Text style={{ fontSize: 22, fontWeight: '700', color: C.scam }}>Something went wrong</Text>
      <Text selectable style={{ fontSize: 16, color: C.on, marginTop: 8 }}>{String(error?.message || error)}</Text>
      <ScrollView style={{ flex: 1, marginTop: 12 }}>
        <Text selectable style={{ fontSize: 12, color: C.mute, fontFamily: 'monospace' }}>{stack}</Text>
      </ScrollView>
      <Pressable onPress={retry} style={{ backgroundColor: C.primary, borderRadius: 999, padding: 14, alignItems: 'center', marginBottom: ins.bottom + 16 }}>
        <Text style={{ color: C.onPrimary, fontSize: 16, fontWeight: '700' }}>Try again</Text>
      </Pressable>
    </View>
  )
}
