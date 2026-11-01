import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useT } from '../i18n.js'
import { Icon, Picture, Sign, TYPE_ICON } from '../icons.jsx'
import { timeAgo } from '../util.js'
import IdentifierInput from './IdentifierInput.jsx'

const VERDICT = {
  KNOWN_SCAM: { cls: 'v-known' },
  SUSPICIOUS: { cls: 'v-susp' },
  NO_REPORTS: { cls: 'v-none' },
  VERIFIED_BUSINESS: { cls: 'v-ok' },
}

export default function Check({ areas, go, initial = '', initialType }) {
  const { t } = useT()
  const [value, setValue] = useState(initial)
  const [type, setType] = useState(initialType || 'phone')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [multi, setMulti] = useState([])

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

  // A pasted message with several identifiers: check them all at once, show the first in full.
  const checkAll = async ({ ids }) => {
    if (ids.length < 2) return setMulti([])
    const found = await Promise.all(ids.slice(0, 6).map((id) =>
      api.lookup(id.type, id.value).then((r) => ({ ...r, asked: id.value, type: id.type }), () => null)))
    setMulti(found.filter(Boolean))
  }

  useEffect(() => {
    if (initial) check(initial, initialType || 'phone')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="screen check">
      <h2 className="title">{t('check.title')}</h2>
      <IdentifierInput value={value} type={type} autoFocus={!initial}
        onChange={(v, ty) => { setValue(v); setType(ty); setResult(null) }} onSubmit={() => check()} showPicks={false}
        onMessage={(res) => { checkAll(res); check(res.ids[0].value, res.ids[0].type) }} />
      <button className="btn primary wide" disabled={busy || !value.trim()} onClick={() => check()}>
        <Icon name="search" /> {t('check.go')}
      </button>
      {error && <p className="error">{t(error)}</p>}
      {multi.length > 1 && (
        <div className="multi">
          <span className="hint">{t('msg.checked')}</span>
          {multi.map((m) => (
            <button key={m.type + m.asked} className={`btn ${VERDICT[m.verdict].cls} ${result?.asked === m.asked ? 'on' : ''}`}
              onClick={() => { setValue(m.asked); setType(m.type); setResult(m) }}>
              <Sign verdict={m.verdict} size={28} /><span className="val">{m.display_value}</span><strong>{verdictTitle(m, t)}</strong>
            </button>
          ))}
        </div>
      )}
      {result && <Result r={result} areas={areas} go={go} />}
    </div>
  )
}

function Result({ r, areas, go }) {
  const { t, lang } = useT()
  const v = VERDICT[r.verdict]
  const title = verdictTitle(r, t)
  const areaName  = (p) => areas.find((a) => a.pincode === p)?.locality || p
  const scamType = r.scam_type || 'other'
  const under = r.dispute?.status === 'under_review'

  const warn = r.verdict === 'KNOWN_SCAM' || r.verdict === 'SUSPICIOUS'

  return (
    <article className={`result ${v.cls}`} aria-live="polite">
      <header className="verdict">
        <Sign verdict={r.verdict} size={68} />
        <div>
          <h3>{title}</h3>
          <p>{t(`verdict.${r.verdict}.sub`)}</p>
        </div>
      </header>
      <div className="result-body">
        <p className="value">{r.display_value}</p>
        {under && <p className="badge review"><Icon name="clock" size={18} /> {t('dispute.badge')}</p>}
        {under && r.dispute.contested && <p className="badge contested">{t('dispute.contested')}</p>}

        {warn && (
          <div className="dont">
            <span><Icon name="close" size={18} /> {t('result.dont.pay')}</span>
            <span><Icon name="close" size={18} /> {t('result.dont.otp')}</span>
          </div>
        )}
        {warn && (
          <section className="advice">
            <span className="plate"><Picture type={scamType} size={56} /></span>
            <p><b>{t(`st.${scamType}`)}.</b> {t(`adv.${scamType}`)}</p>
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
          <a className="btn primary" href="tel:1930"><Icon name="call" size={20} /> {t('result.call')}</a>
          {r.verdict !== 'VERIFIED_BUSINESS' && (
            <button className="btn" onClick={() => go('report', { value: r.asked, type: r.type })}>
              <Icon name="megaphone" size={20} /> {t('result.report')}
            </button>
          )}
          <a className="btn" href="https://cybercrime.gov.in" target="_blank" rel="noreferrer">
            <Icon name="globe" size={20} /> {t('result.portal')}
          </a>
        </div>
        {warn && !under && (
          <button className="link-btn" onClick={() => go('dispute', { value: r.asked, type: r.type })}>
            {t('result.mine')}
          </button>
        )}
      </div>
    </article>
  )
}

function verdictTitle(r, t) {
  const n = r.distinct_reporters
  return r.verdict === 'KNOWN_SCAM' ? t('verdict.KNOWN_SCAM', { n })
    : r.verdict === 'SUSPICIOUS' ? (n === 1 ? t('verdict.SUSPICIOUS.1') : t('verdict.SUSPICIOUS', { n }))
      : r.verdict === 'VERIFIED_BUSINESS' ? t('verdict.VERIFIED_BUSINESS', { name: r.verified_name || '' })
        : t('verdict.NO_REPORTS')
}

// English: the server's own sentence. Hindi: the same reason from its code.
function whyText(w, r, t, lang) {
  if (lang === 'en') return w.text
  const params = { count: r.report_count, distinct: r.distinct_reporters }
  let s = t(`why.${w.code}`, params)
  if (w.code === 'COORDINATED' && w.signs?.length) s += ' ' + w.signs.map((c) => t(`sign.${c}`)).join(', ') + '।'
  return s
}
