import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useT } from '../i18n.js'
import { Icon } from '../icons.jsx'
import { Alerts } from './MapScreen.jsx'

// Two doors (Check, Report), the local alert, this week's count and the helpline. Nothing else competes.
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
      {alerts.length > 0 && <Alerts alerts={alerts} areas={areas} compact onOpen={() => go('map')} />}

      <button className="door door-check" onClick={() => go('check')}>
        <Icon name="search" size={34} />
        <b>{t('home.check')}</b>
        <small>{t('home.check.sub')}</small>
      </button>
      <button className="door door-report" onClick={() => go('report')}>
        <Icon name="megaphone" size={34} />
        <b>{t('home.report')}</b>
        <small>{t('home.report.sub')}</small>
      </button>

      <button className="line-link" onClick={() => go('map')}>
        <Icon name="map" size={22} />
        <span>
          <b>{t('home.map')}</b>
          <small>
            {week ? `${area.locality}: ${t('map.count', { n: week.count })}, ${t('map.mostly', { type: t(`st.${week.top_scam_type}`) })}`
              : t('map.none')}
          </small>
        </span>
        <Icon name="back" size={18} className="flip" />
      </button>

      <a className="helpline" href="tel:1930">
        <span><b>{t('home.help')}</b><small>{t('home.help.sub')}</small></span>
        <strong>1930</strong>
      </a>
    </div>
  )
}
