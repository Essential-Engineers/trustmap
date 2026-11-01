import { useT } from '../i18n.js'
import { Sign } from '../icons.jsx'

// Shown whenever the server answers LICENSE_EXPIRED. App.jsx polls /license and closes it on renewal.
export default function Expired() {
  const { t } = useT()
  return (
    <div className="expired" role="alert">
      <Sign verdict="SUSPICIOUS" size={84} />
      <h1>{t('expired.title')}</h1>
      <p className="lead">{t('expired.sub')}</p>
      <p className="muted">{t('expired.wait')}</p>
      <div className="pulse" aria-hidden="true" />
    </div>
  )
}
