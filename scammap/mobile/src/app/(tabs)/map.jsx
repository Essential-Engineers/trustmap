// Map: last 7 days by area. Leaflet in a WebView (no Google Maps key); each area sits at the brief's point
// for it, never a reporter's location. The list and alerts below carry the same information as the map.
import Constants from 'expo-constants'
import { useEffect, useMemo, useState } from 'react'
import { Pressable, RefreshControl, ScrollView, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { WebView } from 'react-native-webview'
import { api } from '../../lib/api'
import { useApp } from '../../lib/state'
import { usual } from '../../lib/util'
import { Picture, Shape, T } from '../../ui/kit'
import TopBar from '../../ui/TopBar'
import { C, R, SEV } from '../../ui/theme'

const SCOPES = [{ key: 'near', radius: 2, zoom: 13 }, { key: 'city', radius: 40, zoom: 11 }, { key: 'india', radius: null, zoom: 5 }]

function mapHtml(center, zoom, clusters, fit) {
  const pts = clusters.map((c) => ({ lat: c.lat, lng: c.lng, n: c.count, sev: c.severity, name: c.locality }))
  return `<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>html,body,#m{margin:0;height:100%;background:#e2e8f8}.leaflet-tile-pane{filter:saturate(.35) brightness(1.04)}
.p{display:flex;align-items:center;justify-content:center;border-radius:50%;color:#fff;font:700 14px sans-serif;border:3px solid #fff;box-shadow:0 2px 6px rgba(16,25,43,.3)}</style>
</head><body><div id="m"></div><script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script>
var sev=${JSON.stringify(SEV)}, pts=${JSON.stringify(pts)};
var m=L.map('m',{zoomControl:false,attributionControl:true}).setView([${center.lat},${center.lng}],${zoom});
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:18,attribution:'&copy; OpenStreetMap'}).addTo(m);
var b=[];pts.forEach(function(p){var s=Math.round(30+Math.min(26,Math.sqrt(p.n)*5));
L.marker([p.lat,p.lng],{icon:L.divIcon({className:'',iconSize:[s,s],html:'<div class="p" style="width:'+s+'px;height:'+s+'px;background:'+sev[p.sev]+(p.sev==='MED'?';color:#4a3300':'')+'">'+p.n+'</div>'})}).bindPopup('<b>'+p.name+'</b>').addTo(m);b.push([p.lat,p.lng]);});
if(${fit ? 'true' : 'false'}&&b.length>1)m.fitBounds(b,{padding:[30,30],maxZoom:11});
</script></body></html>`
}

export default function MapTab() {
  const { t, area, areas, refresh } = useApp()
  const ins = useSafeAreaInsets()
  const [scope, setScope] = useState('city')
  const [clusters, setClusters] = useState([])
  const [alerts, setAlerts] = useState([])
  const [loading, setLoading] = useState(false)
  const s = SCOPES.find((x) => x.key === scope)

  const load = () => {
    if (!area) return
    setLoading(true)
    Promise.all([
      api.map(s.radius ? area.pincode : null, s.radius).then((d) => setClusters(d.clusters)),
      api.alerts(area.pincode).then((d) => setAlerts(d.alerts)),
    ]).catch(() => {}).finally(() => setLoading(false))
  }
  useEffect(load, [area, scope, refresh])

  const html = useMemo(() => (area ? mapHtml(area, s.zoom, clusters, scope === 'india') : null), [area, s.zoom, clusters, scope])
  const name = (p) => areas.find((a) => a.pincode === p)?.locality || p

  return (
    <View style={{ flex: 1, backgroundColor: C.surface, paddingTop: ins.top }}>
      <TopBar />
      <ScrollView contentContainerStyle={{ padding: 16, gap: 12, paddingBottom: 28 }}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={load} colors={[C.primary]} />}>
        <T w={800} size={28} style={{ lineHeight: 32 }}>{t('map.title')}</T>
        <View style={{ flexDirection: 'row', backgroundColor: C.container, borderRadius: R.full, padding: 4 }}>
          {SCOPES.map((x) => (
            <Pressable key={x.key} onPress={() => setScope(x.key)}
              style={{ flex: 1, minHeight: 44, borderRadius: R.full, alignItems: 'center', justifyContent: 'center', backgroundColor: scope === x.key ? C.high : 'transparent' }}>
              <T w={700} size={14} color={scope === x.key ? C.on : C.mute}>{t(`map.${x.key}`)}</T>
            </Pressable>
          ))}
        </View>
        <View style={{ height: 300, borderRadius: R.xl, overflow: 'hidden', backgroundColor: C.container }}>
          {html && <WebView key={scope + clusters.length} originWhitelist={['*']} source={{ html, baseUrl: Constants.expoConfig?.extra?.apiBase }}
            style={{ backgroundColor: C.container }} scrollEnabled={false} nestedScrollEnabled />}
        </View>

        {clusters.length === 0 ? <T color={C.mute}>{t('map.none')}</T> : clusters.map((c) => (
          <View key={c.pincode} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: C.high, borderRadius: R.l, padding: 12 }}>
            <Picture type={c.top_scam_type} size={42} />
            <View style={{ flex: 1 }}>
              <T w={700}>{c.locality}, {c.city}</T>
              <T size={13} color={C.mute}>{t(`st.${c.top_scam_type}`)}</T>
            </View>
            <View style={{ alignItems: 'flex-end' }}>
              <T w={800} size={24} color={SEV[c.severity]} style={{ lineHeight: 26 }}>{c.count}</T>
              <T size={12} color={C.mute}>{t(`map.sev.${c.severity}`)}</T>
            </View>
          </View>
        ))}

        <T w={700} size={18} style={{ marginTop: 8 }}>{t('alerts.title')}</T>
        {alerts.length === 0 ? <T color={C.mute}>{t('alerts.none')}</T> : alerts.map((a, i) => (
          <View key={i} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: C.warnC, borderRadius: R.l, padding: 14 }}>
            <Shape kind="cookie" size={36} color={C.warn} />
            <T w={600} color={C.onWarnC} style={{ flex: 1 }}>
              {a.type === 'SPIKE'
                ? t('alerts.SPIKE', { area: name(a.pincode), count: a.count, usual: usual(a.baseline_per_day, t) })
                : t('alerts.NEW_TYPE', { area: name(a.pincode), type: t(`st.${a.scam_type}`) })}
            </T>
          </View>
        ))}
      </ScrollView>
    </View>
  )
}
