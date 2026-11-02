import L from 'leaflet'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { useT } from '../i18n.js'
import { Icon, Sign } from '../icons.jsx'

const SCOPES = [
  { key: 'near', radius: 2 },
  { key: 'city', radius: 40 },
  { key: 'india', radius: null },
]

export default function MapScreen({ area, areas, refresh }) {
  const { t } = useT()
  const [scope, setScope] = useState('city')
  const [clusters, setClusters] = useState([])
  const [alerts, setAlerts] = useState([])
  const box = useRef(null)
  const map = useRef(null)
  const layer = useRef(null)

  useEffect(() => {
    if (!area) return
    const s = SCOPES.find((x) => x.key === scope)
    api.map(s.radius ? area.pincode : null, s.radius).then((d) => setClusters(d.clusters)).catch(() => {})
    api.alerts(area.pincode).then((d) => setAlerts(d.alerts)).catch(() => {})
  }, [area, scope, refresh])

  // Leaflet map, created once. Each area sits at its official point from data/areas.csv, never a reporter's location.
  useEffect(() => {
    if (!box.current || map.current || !area) return
    map.current = L.map(box.current, { zoomControl: true, attributionControl: true }).setView([area.lat, area.lng], 11)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18,
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map.current)
    layer.current = L.layerGroup().addTo(map.current)
    return () => {
      map.current.remove()
      map.current = null
    }
  }, [area])

  useEffect(() => {
    if (!map.current || !layer.current) return
    layer.current.clearLayers()
    const pts = []
    for (const c of clusters) {
      const sz = Math.round(28 + Math.min(28, Math.sqrt(c.count) * 5))
      L.marker([c.lat, c.lng], {
        icon: L.divIcon({ className: 'pin-wrap', iconSize: [sz, sz],
          html: `<span class="pin sev-${c.severity}" style="width:${sz}px;height:${sz}px">${c.count}</span>` }),
        title: c.locality,
      })
        .bindPopup(`<b>${c.locality}</b><br>${t('map.count', { n: c.count })}, ${t('map.mostly', { type: t(`st.${c.top_scam_type}`) })}`)
        .addTo(layer.current)
      pts.push([c.lat, c.lng])
    }
    if (scope === 'india' && pts.length > 1) map.current.fitBounds(pts, { padding: [30, 30], maxZoom: 11 })
    else if (area) map.current.setView([area.lat, area.lng], scope === 'near' ? 13 : scope === 'city' ? 11 : 5)
  }, [clusters, scope, area, t])

  return (
    <div className="screen map-screen">
      <h2 className="title">{t('map.title')}</h2>
      <div className="seg three">
        {SCOPES.map((s) => (
          <button key={s.key} className={scope === s.key ? 'on' : ''} onClick={() => setScope(s.key)}>{t(`map.${s.key}`)}</button>
        ))}
      </div>
      <div ref={box} className="leaflet-box" role="img" aria-label={t('map.title')} />
      {clusters.length === 0 ? <p className="muted">{t('map.none')}</p> : (
        <ul className="cluster-list">
          {clusters.map((c) => (
            <li key={c.pincode}>
              <i className={`sev sev-${c.severity}`} />
              <span><span><b>{c.locality}</b>, {c.city}</span><small>{t(`st.${c.top_scam_type}`)}</small></span>
              <span className="count"><b>{c.count}</b><small>{t(`map.sev.${c.severity}`)}</small></span>
            </li>
          ))}
        </ul>
      )}
      <h3 className="subtitle">{t('alerts.title')}</h3>
      {alerts.length ? <Alerts alerts={alerts} areas={areas} /> : <p className="muted">{t('alerts.none')}</p>}
    </div>
  )
}

export function Alerts({ alerts, areas, compact, onOpen }) {
  const { t } = useT()
  const name = (p) => areas.find((a) => a.pincode === p)?.locality || p
  // Whole numbers people understand: "usually 1 a week", never "0.14 a day".
  const usual = (b) => (b >= 1 ? t('alerts.usual.day', { n: Math.round(b) })
    : b * 7 >= 0.5 ? t('alerts.usual.week', { n: Math.max(1, Math.round(b * 7)) }) : t('alerts.usual.none'))
  const text = (a) =>
    a.type === 'SPIKE'
      ? t('alerts.SPIKE', { area: name(a.pincode), count: a.count, usual: usual(a.baseline_per_day) })
      : t('alerts.NEW_TYPE', { area: name(a.pincode), type: t(`st.${a.scam_type}`) })
  const list = compact ? alerts.slice(0, 2) : alerts
  return (
    <div className={`alerts ${compact ? 'compact' : ''}`} onClick={onOpen} role={onOpen ? 'button' : undefined}>
      {list.map((a, i) => (
        <p key={i} className="alert"><Sign verdict="SUSPICIOUS" size={24} /> <span>{text(a)}</span></p>
      ))}
    </div>
  )
}
