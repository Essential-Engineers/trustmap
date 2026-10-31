import { useState } from 'react'
import { api } from '../api.js'
import { useT } from '../i18n.js'
import { Icon } from '../icons.jsx'
import IdentifierInput from './IdentifierInput.jsx'

// A business asks for a review of its number (POST /challenges). The review always ends.
export default function Dispute({ go, initial = '', initialType }) {
  const { t } = useT()
  const [value, setValue] = useState(initial)
  const [type, setType] = useState(initialType || 'phone')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [proof, setProof] = useState('')
  const [state, setState] = useState({ busy: false, msg: null, ok: false })

  const send = async () => {
    setState({ busy: true, msg: null, ok: false })
    try {
      await api.dispute({ identifier_type: type, identifier_value: value.trim(), claimant_name: name.trim(),
        contact_email: email.trim(), proof_note: proof.trim() })
      setState({ busy: false, msg: 'disp.done', ok: true })
    } catch (e) {
      const msg = e.code === 'CHALLENGE_CLOSED' ? 'disp.closed' : e.code === 'INVALID_IDENTIFIER' ? 'check.invalid'
        : e.code === 'OFFLINE' ? 'err.offline' : 'err.generic'
      setState({ busy: false, msg, ok: false })
    }
  }

  if (state.ok) {
    return (
      <div className="screen done">
        <Icon name="clock" size={64} />
        <h2>{t('disp.done')}</h2>
        <button className="btn primary wide" onClick={() => go('check', { value: value.trim(), type })}>
          <Icon name="search" /> {t('home.check')}
        </button>
      </div>
    )
  }

  return (
    <div className="screen dispute">
      <h2><Icon name="shield" /> {t('disp.title')}</h2>
      <p className="muted">{t('disp.sub')}</p>
      <IdentifierInput value={value} type={type} onChange={(v, ty) => { setValue(v); setType(ty) }} />
      <label className="label" htmlFor="d-name">{t('disp.name')}</label>
      <input id="d-name" className="field" value={name} maxLength="200" onChange={(e) => setName(e.target.value)} />
      <label className="label" htmlFor="d-email">{t('disp.email')}</label>
      <input id="d-email" className="field" type="email" value={email} maxLength="200" onChange={(e) => setEmail(e.target.value)} />
      <label className="label" htmlFor="d-proof">{t('disp.proof')}</label>
      <textarea id="d-proof" className="field" rows="3" maxLength="2000" value={proof} onChange={(e) => setProof(e.target.value)} />
      {state.msg && <p className="error">{t(state.msg)}</p>}
      <button className="btn primary wide" disabled={state.busy || !value.trim() || !name.trim()} onClick={send}>
        {t('disp.send')}
      </button>
    </div>
  )
}
