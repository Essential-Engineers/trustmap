import L from 'leaflet'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { useT } from '../i18n.js'
import { Icon } from '../icons.jsx'

const SCOPES = [
  { key: 'near', radius: 2 },
  { key: 'city', radius: 40 },
  { key: 'india', radius: null },
]
const SEV_COLOR = { CRIT: '#b3261e', HIGH: '#d9730d', MED: '#c9a000' }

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

  // Leaflet map, created once. Each area sits at the brief's point for it, never a reporter's location.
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
      const r = 8 + Math.min(26, Math.sqrt(c.count) * 5)
      L.circleMarker([c.lat, c.lng], {
        radius: r, color: SEV_COLOR[c.severity], fillColor: SEV_COLOR[c.severity], fillOpacity: 0.45, weight: 2,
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
      <h2>{t('map.title')}</h2>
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
              <i className="sev" style={{ background: SEV_COLOR[c.severity] }} />
              <span><span><b>{c.locality}</b>, {c.city}</span><small>{t(`st.${c.top_scam_type}`)}</small></span>
              <span className="count"><b>{c.count}</b><small>{t(`map.sev.${c.severity}`)}</small></span>
            </li>
          ))}
        </ul>
      )}
      <h3><Icon name="bell" size={20} /> {t('alerts.title')}</h3>
      {alerts.length ? <Alerts alerts={alerts} areas={areas} /> : <p className="muted">{t('alerts.none')}</p>}
    </div>
  )
}

export function Alerts({ alerts, areas, compact, onOpen }) {
  const { t } = useT()
  const name = (p) => areas.find((a) => a.pincode === p)?.locality || p
  const text = (a) =>
    a.type === 'SPIKE'
      ? t('alerts.SPIKE', { area: name(a.pincode), count: a.count, base: a.baseline_per_day })
      : t('alerts.NEW_TYPE', { area: name(a.pincode), type: t(`st.${a.scam_type}`) })
  const list = compact ? alerts.slice(0, 2) : alerts
  return (
    <div className={`alerts ${compact ? 'compact' : ''}`} onClick={onOpen} role={onOpen ? 'button' : undefined}>
      {list.map((a, i) => (
        <p key={i} className="alert"><Icon name="bell" size={20} /> {text(a)}</p>
      ))}
    </div>
  )
}
