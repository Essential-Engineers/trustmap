import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useT } from '../i18n.js'
import { Icon, TYPE_ICON } from '../icons.jsx'
import { timeAgo } from '../util.js'
import IdentifierInput from './IdentifierInput.jsx'

const VERDICT = {
  KNOWN_SCAM: { cls: 'v-known', icon: 'warn' },
  SUSPICIOUS: { cls: 'v-susp', icon: 'warn' },
  NO_REPORTS: { cls: 'v-none', icon: 'question' },
  VERIFIED_BUSINESS: { cls: 'v-ok', icon: 'shield' },
}

export default function Check({ areas, go, initial = '', initialType }) {
  const { t } = useT()
  const [value, setValue] = useState(initial)
  const [type, setType] = useState(initialType || 'phone')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const check = async (v = value, ty = type) => {
    if (!v.trim()) return
    setBusy(true)
    setError(null)
    try {
      setResult({ ...(await api.lookup(ty, v.trim())), asked: v.trim(), type: ty })
    } catch (e) {
      setResult(null)
      setError(e.status === 400 ? 'check.invalid' : e.code === 'OFFLINE' ? 'err.offline' : 'err.generic')
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (initial) check(initial, initialType || 'phone')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="screen check">
      <h2>{t('check.title')}</h2>
      <IdentifierInput value={value} type={type} autoFocus={!initial}
        onChange={(v, ty) => { setValue(v); setType(ty); setResult(null) }} onSubmit={() => check()} />
      <button className="btn primary wide" disabled={busy || !value.trim()} onClick={() => check()}>
        <Icon name="search" /> {t('check.go')}
      </button>
      {error && <p className="error">{t(error)}</p>}
      {result && <Result r={result} areas={areas} go={go} />}
    </div>
  )
}

function Result({ r, areas, go }) {
  const { t, lang } = useT()
  const v = VERDICT[r.verdict]
  const n = r.distinct_reporters
  const title =
    r.verdict === 'KNOWN_SCAM' ? t('verdict.KNOWN_SCAM', { n })
      : r.verdict === 'SUSPICIOUS' ? (n === 1 ? t('verdict.SUSPICIOUS.1') : t('verdict.SUSPICIOUS', { n }))
        : r.verdict === 'VERIFIED_BUSINESS' ? t('verdict.VERIFIED_BUSINESS', { name: r.verified_name || '' })
          : t('verdict.NO_REPORTS')
  const areaName = (p) => areas.find((a) => a.pincode === p)?.locality || p
  const scamType = r.scam_type || 'other'
  const under = r.dispute?.status === 'under_review'

  return (
    <article className={`result ${v.cls}`} aria-live="polite">
      <div className="verdict">
        <Icon name={v.icon} size={40} />
        <div>
          <h3>{title}</h3>
          <p>{t(`verdict.${r.verdict}.sub`)}</p>
        </div>
      </div>
      <p className="value">{r.display_value}</p>
      {under && <p className="badge review"><Icon name="clock" size={18} /> {t('dispute.badge')}</p>}
      {under && r.dispute.contested && <p className="badge contested">{t('dispute.contested')}</p>}

      {r.verdict !== 'VERIFIED_BUSINESS' && r.verdict !== 'NO_REPORTS' && (
        <section className="advice">
          <h4><Icon name={TYPE_ICON[scamType] || 'question'} size={20} /> {t(`st.${scamType}`)}</h4>
          <p>{t(`adv.${scamType}`)}</p>
        </section>
      )}
      {r.verdict === 'NO_REPORTS' && <section className="advice"><p>{t('adv.other')}</p></section>}

      <details className="why">
        <summary>{t('result.why')}</summary>
        <ul>
          {r.why.map((w, i) => <li key={i}>{whyText(w, r, t, lang)}</li>)}
        </ul>
      </details>

      {r.evidence.length > 0 && (
        <section className="recent">
          <h4>{t('result.recent')}</h4>
          <ul>
            {r.evidence.slice(0, 5).map((e, i) => (
              <li key={i}>
                <Icon name={TYPE_ICON[e.scam_type] || 'question'} size={18} />
                <span>{t(`ch.${e.channel}`)} · {t(`st.${e.scam_type}`)} · {areaName(e.pincode)} · {timeAgo(e.occurred_at, t)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="result-actions">
        {r.verdict !== 'VERIFIED_BUSINESS' && (
          <button className="btn" onClick={() => go('report', { value: r.asked, type: r.type })}>
            <Icon name="megaphone" size={20} /> {t('result.report')}
          </button>
        )}
        <a className="btn" href="tel:1930"><Icon name="call" size={20} /> {t('result.call')}</a>
        <a className="btn" href="https://cybercrime.gov.in" target="_blank" rel="noreferrer">
          <Icon name="globe" size={20} /> {t('result.portal')}
        </a>
      </div>
      {r.verdict !== 'VERIFIED_BUSINESS' && r.verdict !== 'NO_REPORTS' && !under && (
        <button className="link-btn" onClick={() => go('dispute', { value: r.asked, type: r.type })}>
          {t('result.mine')}
        </button>
      )}
    </article>
  )
}

// English: the server's own sentence. Hindi: the same reason from its code.
function whyText(w, r, t, lang) {
  if (lang === 'en') return w.text
  const params = { count: r.report_count, distinct: r.distinct_reporters }
  let s = t(`why.${w.code}`, params)
  if (w.code === 'COORDINATED' && w.signs?.length) s += ' ' + w.signs.map((c) => t(`sign.${c}`)).join(', ') + '।'
  return s
}
