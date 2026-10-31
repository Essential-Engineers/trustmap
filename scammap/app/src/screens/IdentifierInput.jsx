import { useT } from '../i18n.js'
import { Icon } from '../icons.jsx'
import { detectType } from '../util.js'

const TYPES = ['phone', 'upi', 'url', 'sender_id']

// One box for a phone number, UPI ID, link or SMS sender. The type is guessed; tap a chip to change it.
export default function IdentifierInput({ value, type, onChange, onSubmit, autoFocus }) {
  const { t } = useT()
  const set = (v, ty) => onChange(v, ty === undefined ? detectType(v) || type || 'phone' : ty)

  const paste = async () => {
    try {
      const text = await navigator.clipboard.readText()
      if (text) set(text.trim())
    } catch {
      /* clipboard not allowed: the user can long-press and paste */
    }
  }

  return (
    <div className="ident">
      <div className="ident-row">
        <input
          className="field big"
          inputMode={type === 'phone' ? 'tel' : 'text'}
          autoCapitalize="off"
          autoCorrect="off"
          spellCheck="false"
          autoFocus={autoFocus}
          placeholder={t('check.placeholder')}
          value={value}
          onChange={(e) => set(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && onSubmit && onSubmit()}
        />
        <button type="button" className="paste" onClick={paste}><Icon name="paste" size={20} /> {t('check.paste')}</button>
      </div>
      <div className="type-chips">
        {TYPES.map((ty) => (
          <button type="button" key={ty} className={`chip ${type === ty ? 'on' : ''}`} onClick={() => set(value, ty)}>
            {t(`check.type.${ty}`)}
          </button>
        ))}
      </div>
    </div>
  )
}
