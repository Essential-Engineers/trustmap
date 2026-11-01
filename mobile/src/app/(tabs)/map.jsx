// Map: last 7 days by area, map first. The map fills the screen; each area is a tag with its count and name,
// placed at the brief's point for that area, never a reporter's location. A bottom sheet carries the total,
// alerts, the main scam type and the area list, so the same information is there without the map.
// Base map: OpenFreeMap (free, no key) drawn by MapLibre inside a WebView, tinted to the app's blue.
import Constants from 'expo-constants'
import { useEffect, useMemo, useRef, useState } from 'react'
import { LayoutAnimation, Pressable, ScrollView, useWindowDimensions, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { WebView } from 'react-native-webview'
import { api } from '../../lib/api'
import { useApp } from '../../lib/state'
import { usual } from '../../lib/util'
import { Icon, Picture, Shape, T } from '../../ui/kit'
import TopBar from '../../ui/TopBar'
import { C, R, SEV } from '../../ui/theme'

const cap = (x) => x.charAt(0).toUpperCase() + x.slice(1)
const SCOPES = [{ key: 'near', radius: 2 }, { key: 'city', radius: 40 }, { key: 'india', radius: null }]

// The page inside the WebView. It is built once per language; data arrives later through setData().
function mapHtml(lang) {
  return `<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<link rel="stylesheet" href="https://unpkg.com/maplibre-gl@5.24.0/dist/maplibre-gl.css">
<style>html,body,#m{margin:0;height:100%;background:#EEF2FA}
.tag{display:flex;align-items:center;gap:6px;background:#fff;border-radius:999px;padding:4px 10px 4px 4px;box-shadow:0 2px 8px rgba(16,25,43,.22);font:700 13px sans-serif;color:#10192B;white-space:nowrap;cursor:pointer}
.tag b{min-width:26px;height:26px;border-radius:999px;color:#fff;display:flex;align-items:center;justify-content:center;padding:0 6px;box-sizing:border-box}
.tag.mine{background:#10192B;color:#fff}.tag.sel{outline:3px solid #1B5FC1}
.tag.dot{padding:3px;gap:0}.tag.dot span{display:none}</style>
</head><body><div id="m"></div><script src="https://unpkg.com/maplibre-gl@5.24.0/dist/maplibre-gl.js"></script><script>
var HI=${lang === 'hi' ? 'true' : 'false'}, map, ready=false, pending=null, marks=[];
function post(o){window.ReactNativeWebView&&window.ReactNativeWebView.postMessage(JSON.stringify(o))}
function tint(){map.getStyle().layers.forEach(function(l){var id=l.id;function p(k,v){try{map.setPaintProperty(id,k,v)}catch(e){}}
 if(l.type==='background')p('background-color','#EEF2FA');
 if(id==='water')p('fill-color','#CFDDF6');
 if(id==='park'||id.indexOf('landcover')===0)p('fill-color','#E4EEE4');
 if(id==='landuse_residential')p('fill-color','#E8EDF7');
 if(id==='building')p('fill-color','#E1E7F3');
 if(l.type==='line'&&id.indexOf('highway')===0)p('line-color','#FFFFFF');
 if(l.type==='symbol'){p('text-color','#5B6478');p('text-halo-color','#EEF2FA');
  if(id.indexOf('label_')===0)try{map.setLayoutProperty(id,'text-field',HI?['coalesce',['get','name:hi'],['get','name:latin'],['get','name']]:['coalesce',['get','name:en'],['get','name:latin'],['get','name']])}catch(e){}}
 if(id.indexOf('shield')>=0)try{map.setLayoutProperty(id,'visibility','none')}catch(e){}})}
// Show names where they fit. Where tags collide, the smaller area shows only its count, and if even that
// collides it is hidden until you zoom in (every area is still in the list below the map).
function declutter(){var placed=[];marks.slice().sort(function(a,b){return b.rank-a.rank}).forEach(function(k){
 var el=k.el.firstChild;el.classList.remove('dot');k.el.style.visibility='visible';var r=el.getBoundingClientRect();
 function hit(r){return placed.some(function(q){return r.left<q.right+4&&r.right>q.left-4&&r.top<q.bottom+2&&r.bottom>q.top-2})}
 if(hit(r)){el.classList.add('dot');r=el.getBoundingClientRect();if(hit(r)){k.el.style.visibility='hidden';return}}placed.push(r)})}
function apply(d){marks.forEach(function(k){k.m.remove()});marks=[];var b=new maplibregl.LngLatBounds();
 map.setPadding({top:d.padTop,bottom:d.padBottom,left:24,right:24});
 d.pts.forEach(function(p){var el=document.createElement('div');
  el.innerHTML='<div class="tag'+(p.mine?' mine':'')+(p.sel?' sel':'')+'"><b style="background:'+p.color+(p.dark?';color:#4a3300':'')+'">'+p.n+'</b><span>'+p.name+'</span></div>';
  el.onclick=function(e){e.stopPropagation();post({type:'tap',pincode:p.pincode})};
  var m=new maplibregl.Marker({element:el,anchor:'center'}).setLngLat([p.lng,p.lat]).addTo(map);
  marks.push({m:m,el:el,rank:(p.mine?1e6:0)+p.n});b.extend([p.lng,p.lat])});
 if(d.fit&&d.pts.length>1)map.fitBounds(b,{maxZoom:12,duration:d.animate?600:0});
 else map.jumpTo({center:[d.center.lng,d.center.lat],zoom:d.zoom});
 setTimeout(declutter,d.animate?650:50)}
window.setData=function(d){if(ready)apply(d);else pending=d};
window.flyTo=function(lat,lng){map.easeTo({center:[lng,lat],zoom:Math.max(map.getZoom(),12.5),duration:600})};
if(typeof maplibregl==='undefined'){post({type:'nomap'})}else{
map=new maplibregl.Map({container:'m',style:'https://tiles.openfreemap.org/styles/positron',center:[78.9,22.5],zoom:4,attributionControl:false});
map.on('style.load',tint);map.on('moveend',declutter);map.on('click',function(){post({type:'tap',pincode:null})});
map.on('load',function(){ready=true;post({type:'ready'});if(pending)apply(pending)});
map.on('error',function(e){if(!ready)post({type:'nomap'})});}
</script></body></html>`
}

export default function MapTab() {
  const { t, lang, area, areas, refresh } = useApp()
  const ins = useSafeAreaInsets()
  const { height } = useWindowDimensions()
  const web = useRef(null)
  const [scope, setScope] = useState('city')
  const [clusters, setClusters] = useState([])
  const [alerts, setAlerts] = useState([])
  const [sel, setSel] = useState(null)
  const [open, setOpen] = useState(false)
  const [headH, setHeadH] = useState(140)
  const [sheetH, setSheetH] = useState(280)
  const [loaded, setLoaded] = useState(0)
  const [noMap, setNoMap] = useState(false)
  const [tries, setTries] = useState(0)
  const s = SCOPES.find((x) => x.key === scope)

  useEffect(() => {
    if (!area) return
    setSel(null)
    api.map(s.radius ? area.pincode : null, s.radius).then((d) => setClusters(d.clusters)).catch(() => {})
    api.alerts(area.pincode).then((d) => setAlerts(d.alerts)).catch(() => {})
  }, [area, scope, refresh])

  const html = useMemo(() => mapHtml(lang), [lang])
  const name = (p) => areas.find((a) => a.pincode === p)?.locality || p
  // All India: one entry per city (placed at its busiest area), so the country view stays readable.
  const shown = useMemo(() => {
    if (scope !== 'india') return clusters
    const by = {}
    for (const c of clusters) {
      const g = by[c.city] || (by[c.city] = { ...c, pincode: `city:${c.city}`, locality: c.city, count: 0, top: c })
      g.count += c.count
      if (c.count > g.top.count) Object.assign(g, { top: c, lat: c.lat, lng: c.lng, top_scam_type: c.top_scam_type })
    }
    return Object.values(by).map((g) => ({ ...g, severity: g.count >= 10 ? 'CRIT' : g.count >= 5 ? 'HIGH' : 'MED' }))
  }, [clusters, scope])
  const sorted = useMemo(() => [...shown].sort((a, b) => b.count - a.count), [shown])
  const total = clusters.reduce((n, c) => n + c.count, 0)
  const topType = useMemo(() => {
    const by = {}
    for (const c of clusters) by[c.top_scam_type] = (by[c.top_scam_type] || 0) + c.count
    return Object.entries(by).sort((a, b) => b[1] - a[1])[0]?.[0] || null
  }, [clusters])
  const picked = sel && shown.find((c) => c.pincode === sel)

  // Send the areas to the map whenever they, the selection or the space around the map change.
  useEffect(() => {
    if (!area || !loaded) return
    const pts = shown.map((c) => ({
      pincode: c.pincode, lat: c.lat, lng: c.lng, n: c.count, name: c.locality, color: SEV[c.severity],
      dark: c.severity === 'MED', mine: c.pincode === area.pincode || c.pincode === `city:${area.city}`, sel: c.pincode === sel,
    }))
    const d = {
      pts, center: { lat: area.lat, lng: area.lng }, zoom: scope === 'near' ? 13 : scope === 'india' ? 4 : 11,
      fit: scope !== 'near', padTop: headH, padBottom: sheetH, animate: false,
    }
    web.current?.injectJavaScript(`window.setData(${JSON.stringify(d)});true;`)
  }, [shown, sel, headH, sheetH, loaded, area, scope])

  const onMessage = (e) => {
    let m
    try { m = JSON.parse(e.nativeEvent.data) } catch { return }
    if (m.type === 'tap') setSel(m.pincode)
    if (m.type === 'nomap') setNoMap(true)
    if (m.type === 'ready') setNoMap(false)
  }
  const pick = (c) => {
    setSel(c.pincode)
    web.current?.injectJavaScript(`window.flyTo(${c.lat},${c.lng});true;`)
  }
  const toggle = () => { LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut); setOpen(!open) }

  const totalText = scope === 'near' ? t('map.total.near', { area: area?.locality || '' })
    : scope === 'india' ? t('map.total.india') : t('map.total.city', { city: area?.city || '' })

  return (
    <View style={{ flex: 1, backgroundColor: '#EEF2FA' }}>
      <WebView key={`${lang}-${tries}`} ref={web} originWhitelist={['*']} source={{ html, baseUrl: Constants.expoConfig?.extra?.apiBase }}
        style={{ flex: 1, backgroundColor: '#EEF2FA' }} onMessage={onMessage} onLoadEnd={() => setLoaded((n) => n + 1)}
        setSupportMultipleWindows={false} overScrollMode="never" />

      {noMap && (
        <View style={{ position: 'absolute', top: headH + 24, left: 24, right: 24, backgroundColor: C.high, borderRadius: R.l, padding: 16, gap: 10, elevation: 4 }}>
          <T w={600}>{t('map.offline')}</T>
          <Pressable onPress={() => { setNoMap(false); setTries((n) => n + 1) }} accessibilityRole="button">
            <T w={700} color={C.primary}>{t('map.retry')}</T>
          </Pressable>
        </View>
      )}

      {/* Header floats over the map. */}
      <View onLayout={(e) => setHeadH(Math.round(e.nativeEvent.layout.height))} pointerEvents="box-none"
        style={{ position: 'absolute', top: 0, left: 0, right: 0, paddingTop: ins.top, paddingBottom: 10, backgroundColor: 'rgba(246,248,254,0.94)' }}>
        <TopBar />
        <View style={{ flexDirection: 'row', backgroundColor: C.high, borderRadius: R.full, padding: 4, marginHorizontal: 16, marginTop: 4, elevation: 3 }}>
          {SCOPES.map((x) => (
            <Pressable key={x.key} onPress={() => setScope(x.key)} accessibilityRole="button" accessibilityState={{ selected: scope === x.key }}
              style={{ flex: 1, minHeight: 44, borderRadius: R.full, alignItems: 'center', justifyContent: 'center', backgroundColor: scope === x.key ? C.pc : 'transparent' }}>
              <T w={700} size={14} color={scope === x.key ? C.onPc : C.mute}>{t(`map.${x.key}`)}</T>
            </Pressable>
          ))}
        </View>
      </View>

      {/* Bottom sheet: tap the handle or the button to show every area. */}
      <View onLayout={(e) => setSheetH(Math.round(e.nativeEvent.layout.height))}
        style={{ position: 'absolute', left: 0, right: 0, bottom: 0, backgroundColor: C.surface, borderTopLeftRadius: R.xl, borderTopRightRadius: R.xl, elevation: 12, paddingHorizontal: 16, paddingBottom: 8, maxHeight: height * 0.72 }}>
        <Pressable onPress={toggle} accessibilityRole="button" accessibilityLabel={open ? t('map.less') : t('map.more')} style={{ alignItems: 'center', paddingVertical: 10 }}>
          <View style={{ width: 36, height: 4, borderRadius: 2, backgroundColor: C.outline }} />
        </Pressable>

        {picked ? (
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: C.high, borderRadius: R.l, padding: 12 }}>
            <Picture type={picked.top_scam_type} size={52} />
            <View style={{ flex: 1 }}>
              <T w={700} size={17}>{picked.locality}{picked.pincode === area?.pincode ? ` · ${t('map.yours')}` : ''}</T>
              <T size={14} color={C.mute}>{t('map.mostly', { type: t(`st.${picked.top_scam_type}`) })}</T>
            </View>
            <View style={{ alignItems: 'flex-end' }}>
              <T w={800} size={26} color={SEV[picked.severity]} style={{ lineHeight: 28 }}>{picked.count}</T>
              <T size={12} color={C.mute}>{t(`map.sev.${picked.severity}`)}</T>
            </View>
            <Pressable onPress={() => setSel(null)} accessibilityRole="button" accessibilityLabel="Close" hitSlop={10}>
              <Icon name="close" size={18} color={C.mute} />
            </Pressable>
          </View>
        ) : clusters.length === 0 ? (
          <T color={C.mute} style={{ paddingVertical: 8 }}>{t('map.none')}</T>
        ) : (
          <View style={{ gap: 10 }}>
            <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }}>
              <T w={800} size={34} style={{ lineHeight: 38 }}>{total}</T>
              <T w={600} color={C.mute} style={{ flexShrink: 1 }}>{totalText}</T>
            </View>
            {alerts.map((a, i) => (
              <View key={i} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: C.warnC, borderRadius: R.l, padding: 12 }}>
                <Shape kind="cookie" size={28} color={C.warn} />
                <T w={600} size={14} color={C.onWarnC} style={{ flex: 1 }}>
                  {a.type === 'SPIKE'
                    ? t('alerts.SPIKE', { area: name(a.pincode), count: a.count, usual: usual(a.baseline_per_day, t) })
                    : t('alerts.NEW_TYPE', { area: name(a.pincode), type: t(`st.${a.scam_type}`) })}
                </T>
              </View>
            ))}
            {topType && (
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: C.high, borderRadius: R.l, padding: 12 }}>
                <Picture type={topType} size={48} />
                <View style={{ flex: 1 }}>
                  <T w={700}>{cap(t('map.mostly', { type: t(`st.${topType}`) }))}</T>
                  <T size={13} color={C.mute} numberOfLines={2}>{t(`adv.${topType}`)}</T>
                </View>
              </View>
            )}
          </View>
        )}

        {sorted.length > 0 && (
          <ScrollView style={{ marginTop: 6, flexGrow: 0 }} scrollEnabled={open}>
            {(open ? sorted : sorted.slice(0, 2)).map((c) => (
              <Pressable key={c.pincode} onPress={() => pick(c)} accessibilityRole="button"
                style={{ flexDirection: 'row', alignItems: 'center', paddingVertical: 10, paddingHorizontal: 4, gap: 10, borderRadius: R.m, backgroundColor: c.pincode === sel ? C.pc : 'transparent' }}>
                <View style={{ flex: 1 }}>
                  <T w={600} numberOfLines={1}>{c.locality}</T>
                </View>
                <T w={800} size={18} color={SEV[c.severity]}>{c.count}</T>
                <T size={13} color={C.mute} style={{ width: 74, textAlign: 'right' }}>{t(`map.sev.${c.severity}`)}</T>
              </Pressable>
            ))}
          </ScrollView>
        )}

        {sorted.length > 2 && (
          <Pressable onPress={toggle} accessibilityRole="button" style={{ alignItems: 'center', paddingVertical: 8 }}>
            <T w={700} color={C.primary}>{open ? t('map.less') : t('map.more')}</T>
          </Pressable>
        )}
        <T size={10} color={C.mute} style={{ textAlign: 'center' }}>{t('map.credit')}</T>
      </View>
    </View>
  )
}
