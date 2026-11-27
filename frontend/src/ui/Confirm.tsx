import type { HTMLAttributes } from 'react'

type Props = {
  question: string
  confirmLabel: string
  pendingLabel: string
  pending: boolean
  tone?: 'danger' | 'neutral'
  onCancel: () => void
  onConfirm: () => void
  hint?: HTMLAttributes<HTMLButtonElement>
}

/** Asks once more inside the footer before an action that cannot be undone. */
export default function Confirm({ question, confirmLabel, pendingLabel, pending, tone = 'danger', onCancel, onConfirm, hint }: Props) {
  return (
    <div className={`foot foot--confirm foot--confirm-${tone}`} role="group" aria-label="Confirmar">
      <p className="foot__question">{question}</p>
      <button type="button" className="button button--secondary" onClick={onCancel} disabled={pending} autoFocus>
        Cancelar
      </button>
      <button
        type="button"
        className={`button ${tone === 'danger' ? 'button--danger' : ''}`}
        onClick={onConfirm}
        disabled={pending}
        {...hint}
      >
        {pending ? pendingLabel : confirmLabel}
      </button>
    </div>
  )
}
