import { useState } from 'react'
import { extractFromMessage } from '../extract.js'
import { useT } from '../i18n.js'
import { Icon } from '../icons.jsx'

// "Paste the scam message": finds the numbers, UPI IDs and links in it on the phone. The message
// itself is never sent or kept, and never becomes the report's note.
export default function MessagePaste({ onFound }) {
  const { t } = useT()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [none, setNone] = useState(false)

  const use = (msg) => {
    const res = extractFromMessage(msg)
    if (!res.ids.length) return setNone(true)
    setText(''); setOpen(false); setNone(false)
    onFound(res)
  }
  const start = async () => {
    try {
      const clip = await navigator.clipboard.readText()
      if (clip && clip.trim()) return use(clip)
    } catch {
      /* clipboard not allowed: show the box so the user can long-press and paste */
    }
    setOpen(true)
  }

  return (
    <div className="msg-paste">
      <button type="button" className="btn wide" onClick={start}><Icon name="message" /> {t('msg.paste')}</button>
      {open && (
        <>
          <textarea className="field" rows="4" autoFocus placeholder={t('msg.placeholder')} value={text}
            onChange={(e) => { setText(e.target.value); setNone(false) }}
            onPaste={(e) => { const v = e.clipboardData.getData('text'); if (v) { e.preventDefault(); use(v) } }} />
          <button type="button" className="btn primary wide" disabled={!text.trim()} onClick={() => use(text)}>{t('msg.find')}</button>
        </>
      )}
      {none && <p className="error">{t('msg.none')}</p>}
      <p className="hint">{t('msg.private')}</p>
    </div>
  )
}
