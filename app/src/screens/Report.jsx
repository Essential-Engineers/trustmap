import { useState } from 'react'
import { api } from '../api.js'
import { CHANNELS, SCAM_TYPES, useT } from '../i18n.js'
import { CHANNEL_ICON, Icon, Picture } from '../icons.jsx'
import { isoLocal, newReportId, reporterId, WHEN } from '../util.js'
import IdentifierInput from './IdentifierInput.jsx'
import MessagePaste from './MessagePaste.jsx'

// Four taps-first steps; the note, screenshot and loss are optional. Under 60 seconds, no login.
export default function Report({ area, areas, go, initial = '', initialType }) {
  const { t } = useT()
  const [step, setStep] = useState(1)
  const [channel, setChannel] = useState(null)
  const [scamType, setScamType] = useState(null)
  const [value, setValue] = useState(initial)
  const [idType, setIdType] = useState(initialType || 'phone')
  const [when, setWhen] = useState('now')
  const [pincode, setPincode] = useState(area?.pincode || areas[0]?.pincode)
  const [more, setMore] = useState(false)
  const [note, setNote] = useState('')
  const [shot, setShot] = useState(false)
  const [lost, setLost] = useState(false)
  const [amount, setAmount] = useState('')
  const [state, setState] = useState({ busy: false, error: null, done: null })
  const [picks, setPicks] = useState([])
  const [guessed, setGuessed] = useState(false)

  // Pasted message: fill what it shows and jump ahead. The user can still go back and change any step.
  const fromMessage = ({ ids, channel: ch, scamType: st }) => {
    setValue(ids[0].value); setIdType(ids[0].type); setPicks(ids.length > 1 ? ids : [])
    if (ch) setChannel(ch)
    if (st) setScamType(st)
    setGuessed(true)
    setStep(!ch ? 1 : !st ? 2 : 3)
  }

  const send = async () => {
    const chosen = areas.find((a) => a.pincode === pincode) || area || { pincode, locality: '', city: '' }
    const now = new Date()
    const minutes = WHEN.find((w) => w.key === when).minutes
    const body = {
      report_id: newReportId(),
      occurred_at: isoLocal(new Date(now.getTime() - minutes * 60000)),
      reported_at: isoLocal(now),
      reporter_id: reporterId(),
      channel,
      scam_type: scamType,
      identifier_type: idType,
      identifier_value: value.trim(),
      pincode: chosen.pincode,
      locality: chosen.locality,
      city: chosen.city,
      note: note.trim(),
      has_screenshot: shot,
      amount_lost_inr: lost ? Math.max(0, parseInt(amount, 10) || 0) : 0,
    }
    setState({ busy: true, error: null, done: null })
    try {
      await api.report(body)
      setState({ busy: false, error: null, done: 'report.done' })
    } catch (e) {
      if (e.status === 429) return setState({ busy: false, error: null, done: 'report.limit' })
      if (e.code === 'INVALID_IDENTIFIER') {
        setStep(3)
        return setState({ busy: false, error: 'check.invalid', done: null })
      }
      setState({ busy: false, error: e.code === 'OFFLINE' ? 'err.offline' : 'err.generic', done: null })
    }
  }

  const reset = () => {
    setStep(1); setChannel(null); setScamType(null); setValue(''); setPicks([]); setGuessed(false); setNote(''); setShot(false)
    setLost(false); setAmount(''); setMore(false); setWhen('now'); setState({ busy: false, error: null, done: null })
  }

  if (state.done) {
    return (
      <div className="screen done">
        <span className="done-mark"><Icon name="check" size={72} /></span>
        <h2>{t(state.done)}</h2>
        <p className="muted">{t('report.done.sub')}</p>
        <button className="btn primary wide" onClick={() => go('check', { value: value.trim(), type: idType })}>
          <Icon name="search" /> {t('home.check')}
        </button>
        <button className="btn wide" onClick={reset}>{t('report.again')}</button>
        <p className="muted">{t('report.help')}</p>
        <div className="result-actions">
          <a className="btn" href="tel:1930"><Icon name="call" size={20} /> {t('result.call')}</a>
          <a className="btn" href="https://cybercrime.gov.in" target="_blank" rel="noreferrer">
            <Icon name="globe" size={20} /> {t('result.portal')}
          </a>
        </div>
      </div>
    )
  }

  return (
    <div className="screen report">
      <div className="row between">
        {step > 1 ? (
          <button className="icon-btn" onClick={() => setStep(step - 1)} aria-label={t('report.back')}><Icon name="back" /></button>
        ) : <span />}
        <span className="muted">{t('report.step', { n: step })}</span>
      </div>
      <div className="ticks" aria-hidden="true">{[1, 2, 3, 4].map((i) => <i key={i} className={i <= step ? 'on' : ''} />)}</div>

      {step === 1 && (
        <>
          <MessagePaste onFound={fromMessage} />
          <h2 className="title">{t('report.channel')}</h2>
          <div className="tiles six">
            {CHANNELS.map((c) => (
              <button key={c} className={`tile ${channel === c ? 'on' : ''}`}
                onClick={() => { setChannel(c); setStep(guessed && scamType ? 3 : 2) }}>
                <Icon name={CHANNEL_ICON[c]} size={34} /><span>{t(`ch.${c}`)}</span>
              </button>
            ))}
          </div>
        </>
      )}

      {step === 2 && (
        <>
          <h2 className="title">{t('report.type')}</h2>
          <div className="tiles pics">
            {[...SCAM_TYPES, 'other'].map((s) => (
              <button key={s} className={`tile ${scamType === s ? 'on' : ''}`} onClick={() => { setScamType(s); setStep(3) }}>
                <span className="plate"><Picture type={s} size={54} /></span><span>{t(`st.${s}`)}</span>
              </button>
            ))}
          </div>
        </>
      )}

      {step === 3 && (
        <>
          <h2 className="title">{t('report.id')}</h2>
          {guessed && <p className="hint">{t('msg.guessed', { ch: t(`ch.${channel}`), st: t(`st.${scamType}`) })}</p>}
          <IdentifierInput value={value} type={idType} autoFocus={!value} picks={picks}
            onChange={(v, ty) => { setValue(v); setIdType(ty); setState((s) => ({ ...s, error: null })) }}
            onSubmit={() => value.trim() && setStep(4)} />
          {state.error && <p className="error">{t(state.error)}</p>}
          <button className="btn primary wide" disabled={!value.trim()} onClick={() => setStep(4)}>{t('report.next')}</button>
        </>
      )}

      {step === 4 && (
        <>
          <h2 className="title">{t('report.when')}</h2>
          <div className="seg">
            {WHEN.map((w) => (
              <button key={w.key} className={when === w.key ? 'on' : ''} onClick={() => setWhen(w.key)}>
                <Icon name="clock" size={18} /> {t(`when.${w.key}`)}
              </button>
            ))}
          </div>
          <label className="label"><Icon name="pin" size={18} /> {t('report.area')}</label>
          <select className="field" value={pincode} onChange={(e) => setPincode(e.target.value)}>
            {areas.map((a) => <option key={a.pincode} value={a.pincode}>{a.locality}, {a.city}</option>)}
          </select>

          <button className="link-btn" onClick={() => setMore(!more)}>{more ? '−' : '+'} {t('report.more')}</button>
          {more && (
            <div className="more">
              <label className="label" htmlFor="note">{t('report.note')}</label>
              <textarea id="note" className="field" rows="3" maxLength="1000" value={note}
                onChange={(e) => setNote(e.target.value)} />
              <p className="hint">{t('report.note.hint')}</p>
              <label className="check-row"><input type="checkbox" checked={shot} onChange={(e) => setShot(e.target.checked)} />
                <Icon name="camera" size={20} /> {t('report.shot')}</label>
              <label className="check-row"><input type="checkbox" checked={lost} onChange={(e) => setLost(e.target.checked)} />
                <Icon name="rupee" size={20} /> {t('report.lost')}</label>
              {lost && <input className="field" inputMode="numeric" placeholder={t('report.amount')} value={amount}
                onChange={(e) => setAmount(e.target.value.replace(/\D/g, ''))} />}
            </div>
          )}
          {state.error && <p className="error">{t(state.error)}</p>}
          <button className="btn report-send wide" disabled={state.busy} onClick={send}>
            <Icon name="megaphone" /> {t('report.send')}
          </button>
        </>
      )}
    </div>
  )
}
