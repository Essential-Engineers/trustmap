import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useT } from '../i18n.js'
import { Icon } from '../icons.jsx'
import { Alerts } from './MapScreen.jsx'

export default function Home({ area, areas, go, refresh }) {
  const { t } = useT()
  const [alerts, setAlerts] = useState([])
  const [week, setWeek] = useState(null)

  useEffect(() => {
    if (!area) return
    api.alerts(area.pincode).then((d) => setAlerts(d.alerts)).catch(() => {})
    api.map(area.pincode, 2).then((d) => setWeek(d.clusters.find((c) => c.pincode === area.pincode) || null))
      .catch(() => {})
  }, [area, refresh])

  return (
    <div className="screen home">
      <p className="tagline">{t('tagline')}</p>
      {alerts.length > 0 && <Alerts alerts={alerts} areas={areas} compact onOpen={() => go('map')} />}

      <button className="action primary" onClick={() => go('check')}>
        <Icon name="search" size={36} />
        <span><b>{t('home.check')}</b><small>{t('home.check.sub')}</small></span>
      </button>
      <button className="action report" onClick={() => go('report')}>
        <Icon name="megaphone" size={36} />
        <span><b>{t('home.report')}</b><small>{t('home.report.sub')}</small></span>
      </button>

      <button className="card week" onClick={() => go('map')}>
        <Icon name="map" size={28} />
        <span>
          <b>{t('home.map')}</b>
          <small>
            {week ? `${area.locality}: ${t('map.count', { n: week.count })}, ${t('map.mostly', { type: t(`st.${week.top_scam_type}`) })}`
              : t('map.none')}
          </small>
        </span>
      </button>

      <a className="card help" href="tel:1930">
        <Icon name="call" size={28} />
        <span><b>{t('home.help')}</b><small>{t('home.help.sub')}</small></span>
      </a>
    </div>
  )
}
