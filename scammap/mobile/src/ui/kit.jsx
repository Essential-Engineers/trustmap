// Building blocks: text, icons, pictures, verdict shapes, buttons, chips, cards and the screen frame.
import { useEffect, useRef } from 'react'
import { Animated, Easing, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import Svg, { Circle, Path, Rect, SvgXml } from 'react-native-svg'
import { ICONS, PICS, TONES } from './glyphs'
import { C, F, R, V } from './theme'

export function T({ w = 400, size = 16, color = C.on, style, children, ...rest }) {
  return (
    <Text style={[{ fontFamily: F[w], fontSize: size, color, lineHeight: Math.round(size * 1.32) }, style]} {...rest}>
      {children}
    </Text>
  )
}

export function Icon({ name, size = 24, color = C.on, stroke = 2.1 }) {
  const body = ICONS[name] || ICONS.question
  const xml = `<svg viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="${stroke}" stroke-linecap="round" stroke-linejoin="round">${body.replaceAll('currentColor', color)}</svg>`
  return <SvgXml xml={xml} width={size} height={size} />
}

// Scene pictures for scam types (semi-abstract with an action cue); always shown with a label.
export function Picture({ type, size = 64 }) {
  const [t1, t2] = TONES[type] || TONES.other
  const body = (PICS[type] || PICS.other).replaceAll('{T1}', t1).replaceAll('{T2}', t2).replaceAll('currentColor', '#121417')
  return <SvgXml xml={`<svg viewBox="0 0 64 56">${body}</svg>`} width={size} height={(size * 56) / 64} />
}

// Verdict shapes: 12-sided cookie (reported scam), soft square (not confirmed), ring (no reports), clover (verified).
const COOKIE = 'M50 2L58.3 9.1 69.1 7.3 72.9 17.6 83.2 21.4 81.4 32.2 88.5 40.5 81.4 48.8 83.2 59.6 72.9 63.4 69.1 73.7 58.3 71.9 50 79 41.7 71.9 30.9 73.7 27.1 63.4 16.8 59.6 18.6 48.8 11.5 40.5 18.6 32.2 16.8 21.4 27.1 17.6 30.9 7.3 41.7 9.1Z'
const CLOVER = 'M50 8c14 0 22 10 22 20 10 0 20 8 20 22s-10 22-20 22c0 10-8 20-22 20s-22-10-22-20C18 72 8 64 8 50s10-22 20-22c0-10 8-20 22-20z'

export function Shape({ kind, size = 48, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 100 100">
      {kind === 'cookie' && <Path d={COOKIE} transform="translate(0 10)" fill={color} stroke={color} strokeWidth={7} strokeLinejoin="round" />}
      {kind === 'clover' && <Path d={CLOVER} fill={color} />}
      {kind === 'soft' && <Rect x={10} y={10} width={80} height={80} rx={30} fill={color} transform="rotate(12 50 50)" />}
      {kind === 'ring' && <Circle cx={50} cy={50} r={38} fill="none" stroke={color} strokeWidth={12} />}
    </Svg>
  )
}

export function VerdictShape({ verdict, size = 48, label }) {
  const v = V[verdict] || V.NO_REPORTS
  return (
    <View style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
      <Shape kind={v.shape} size={size} color={v.fg} />
      {label != null && (
        <View style={StyleSheet.absoluteFill} pointerEvents="none">
          <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
            <T w={800} size={size * 0.34} color={verdict === 'NO_REPORTS' ? C.on : '#fff'}>{label}</T>
          </View>
        </View>
      )}
    </View>
  )
}

// Signature moment: a spinning cookie while checking, then the verdict springs into place.
export function Reveal({ verdict, size = 120, label }) {
  const spin = useRef(new Animated.Value(0)).current
  const pop = useRef(new Animated.Value(verdict ? 1 : 0.7)).current
  useEffect(() => {
    if (!verdict) {
      const loop = Animated.loop(Animated.timing(spin, { toValue: 1, duration: 1400, easing: Easing.linear, useNativeDriver: true }))
      loop.start()
      return () => loop.stop()
    }
    spin.setValue(0)
    pop.setValue(0.6)
    Animated.spring(pop, { toValue: 1, friction: 4, tension: 120, useNativeDriver: true }).start()
    return undefined
  }, [verdict, spin, pop])
  const rotate = spin.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] })
  return (
    <Animated.View style={{ transform: [{ rotate }, { scale: pop }] }}>
      {verdict ? <VerdictShape verdict={verdict} size={size} label={label} /> : <Shape kind="cookie" size={size} color={C.pc} />}
    </Animated.View>
  )
}

export function Button({ title, icon, onPress, kind = 'filled', color, disabled, style, big }) {
  const bg = kind === 'filled' ? color || C.primary : kind === 'tonal' ? C.container : 'transparent'
  const fg = kind === 'filled' ? C.onPrimary : kind === 'tonal' ? C.on : color || C.primary
  return (
    <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button"
      android_ripple={{ color: 'rgba(16,25,43,0.12)', borderless: false }}
      style={({ pressed }) => [s.btn, { backgroundColor: bg, opacity: disabled ? 0.45 : 1, minHeight: big ? 60 : 52 },
        kind === 'outline' && { borderWidth: 1.5, borderColor: C.outline }, pressed && { transform: [{ scale: 0.98 }] }, style]}>
      {icon && <Icon name={icon} size={20} color={fg} />}
      <T w={700} size={big ? 18 : 16} color={fg}>{title}</T>
    </Pressable>
  )
}

export function Chip({ label, on, onPress, icon }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: !!on }}
      style={[s.chip, on ? { backgroundColor: C.pc, borderColor: C.pc } : null]}>
      {icon && <Icon name={icon} size={16} color={on ? C.onPc : C.mute} />}
      <T w={600} size={14} color={on ? C.onPc : C.on}>{label}</T>
    </Pressable>
  )
}

export function Card({ children, style, color = C.high, onPress }) {
  const body = <View style={[s.card, { backgroundColor: color }, style]}>{children}</View>
  return onPress ? <Pressable onPress={onPress} accessibilityRole="button">{body}</Pressable> : body
}

// Scrolling screen with the system bars kept clear.
export function Screen({ children, scroll = true, pad = true, header }) {
  const ins = useSafeAreaInsets()
  const inner = <View style={{ padding: pad ? 16 : 0, gap: 12, paddingBottom: 28 }}>{children}</View>
  return (
    <View style={{ flex: 1, backgroundColor: C.surface, paddingTop: ins.top }}>
      {header}
      {scroll ? <ScrollView keyboardShouldPersistTaps="handled">{inner}</ScrollView> : inner}
    </View>
  )
}

export const s = StyleSheet.create({
  btn: { borderRadius: R.full, paddingHorizontal: 20, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8 },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 14, minHeight: 40, borderRadius: R.full, borderWidth: 1.5, borderColor: C.outline, backgroundColor: C.high },
  card: { borderRadius: R.l, padding: 16, gap: 8 },
  field: { backgroundColor: C.container, borderRadius: R.full, paddingHorizontal: 20, minHeight: 56, fontFamily: F[500], fontSize: 17, color: C.on },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 },
})
