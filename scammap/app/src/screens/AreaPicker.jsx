import { useMemo, useState } from 'react'
import { useT } from '../i18n.js'
import { Icon } from '../icons.jsx'

// Pick an area from the server's list. No GPS: the phone's real location never leaves it.
export default function AreaPicker({ areas, current, onPick, onCancel }) {
  const { t } = useT()
  const [q, setQ] = useState('')
  const groups = useMemo(() => {
    const needle = q.trim().toLowerCase()
    const out = {}
    for (const a of areas) {
      if (needle && !`${a.locality} ${a.city} ${a.pincode}`.toLowerCase().includes(needle)) continue
      ;(out[a.city] ||= []).push(a)
    }
    return out
  }, [areas, q])

  return (
    <div className="screen picker">
      <div className="row between">
        <h2><Icon name="pin" /> {t('area.pick')}</h2>
        {onCancel && <button className="icon-btn" onClick={onCancel} aria-label="Close"><Icon name="close" /></button>}
      </div>
      <p className="muted">{t('area.why')}</p>
      <input className="field" placeholder={t('area.search')} value={q} onChange={(e) => setQ(e.target.value)} />
      {areas.length === 0 && <p className="muted">…</p>}
      {Object.entries(groups).map(([city, list]) => (
        <section key={city}>
          <h3 className="city">{city}</h3>
          <div className="area-list">
            {list.map((a) => (
              <button key={a.pincode} className={`area ${a.pincode === current ? 'on' : ''}`} onClick={() => onPick(a.pincode)}>
                <span>{a.locality}</span>
                <small>{a.pincode}</small>
              </button>
            ))}
          </div>
        </section>
      ))}
    </div>
  )
}
