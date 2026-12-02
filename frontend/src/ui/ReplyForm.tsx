import { useId, useRef, useState, type KeyboardEvent, type SubmitEvent } from 'react'
import { errorMessage } from '../api/client'
import Confirm from './Confirm'
import ConfirmAbandon from './ConfirmAbandon'
import ErrorAlert from './ErrorAlert'
import { hintProps, type Hint } from './hint'
import { useConfirm } from './useConfirm'

export type ReplyAction = 'answer' | 'abandon' | 'approve' | 'reject'

type Quick = { label: string; pending: boolean; onClick: () => void }

type Props = {
  placeholder: string
  submitLabel: string
  sending: boolean
  abandoning: boolean
  error: unknown
  abandonQuestion: string
  onSend: (text: string) => void
  onAbandon: () => void
  onHint?: Hint<ReplyAction>
  /** Approving needs no text: it leads while the box is empty, and sending the text leads once there is some. */
  approve?: { label: string; approving: boolean; onApprove: () => void }
  /** Rejecting needs no text either; it sits before approving, and asks first when there is text to discard. */
  reject?: Quick
  shortcutHint?: string
  avatar?: boolean
  className?: string
}

/** The human's reply to an agent: write and send, or abandon after confirming. */
export default function ReplyForm({
  placeholder,
  submitLabel,
  sending,
  abandoning,
  error,
  abandonQuestion,
  onSend,
  onAbandon,
  onHint,
  approve,
  reject,
  shortcutHint = 'Ctrl + Enter para enviar',
  avatar = true,
  className = '',
}: Props) {
  const [answer, setAnswer] = useState('')
  const [missing, setMissing] = useState(false)
  const confirm = useConfirm<'abandon' | 'approve' | 'reject'>()
  const input = useRef<HTMLTextAreaElement>(null)
  const id = useId()
  const busy = sending || abandoning || Boolean(approve?.approving) || Boolean(reject?.pending)
  const written = answer.trim() !== ''

  function submit(event?: SubmitEvent<HTMLFormElement>) {
    event?.preventDefault()
    if (busy) {
      return
    }
    if (!answer.trim()) {
      setMissing(true)
      input.current?.focus()
      return
    }
    onSend(answer.trim())
  }

  function sendWithKeys(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      submit()
    }
  }

  return (
    <form className={`reply ${avatar ? '' : 'reply--bare'} ${className}`.trim()} onSubmit={submit}>
      {avatar && (
        <span className="avatar avatar--you" aria-hidden="true">
          Tú
        </span>
      )}
      <div className="reply__box">
        <label className="visually-hidden" htmlFor={`${id}-answer`}>
          Tu respuesta
        </label>
        <textarea
          ref={input}
          id={`${id}-answer`}
          className="reply__input"
          value={answer}
          onChange={(event) => {
            setAnswer(event.target.value)
            setMissing(false)
          }}
          onKeyDown={sendWithKeys}
          placeholder={placeholder}
          rows={3}
          disabled={busy}
          aria-invalid={missing || undefined}
          aria-describedby={missing ? `${id}-missing` : undefined}
        />
        {missing && (
          <p className="reply__missing" id={`${id}-missing`}>
            Escribe una respuesta antes de enviarla.
          </p>
        )}
        {error != null && <ErrorAlert>{errorMessage(error)}</ErrorAlert>}
        {confirm.confirming === 'abandon' ? (
          <ConfirmAbandon
            question={abandonQuestion}
            pending={abandoning}
            onCancel={() => {
              confirm.cancel()
              onHint?.(null)
            }}
            onConfirm={onAbandon}
            hint={hintProps(onHint, 'abandon')}
          />
        ) : confirm.confirming === 'approve' && approve ? (
          <Confirm
            tone="neutral"
            question="¿Aprobar sin enviar lo que escribiste? Tu texto se descarta."
            confirmLabel="Sí, aprobar"
            pendingLabel="Aprobando…"
            pending={approve.approving}
            onCancel={() => {
              confirm.cancel()
              onHint?.(null)
            }}
            onConfirm={approve.onApprove}
            hint={hintProps(onHint, 'approve')}
          />
        ) : confirm.confirming === 'reject' && reject ? (
          <Confirm
            tone="neutral"
            question={`¿${reject.label} sin enviar lo que escribiste? Tu texto se descarta.`}
            confirmLabel={`Sí, ${reject.label.toLowerCase()}`}
            pendingLabel="Enviando…"
            pending={reject.pending}
            onCancel={() => {
              confirm.cancel()
              onHint?.(null)
            }}
            onConfirm={reject.onClick}
            hint={hintProps(onHint, 'reject')}
          />
        ) : (
          <div className="foot">
            <button
              ref={confirm.trigger('abandon')}
              type="button"
              className="button button--quiet-danger"
              disabled={busy}
              onClick={() => confirm.ask('abandon')}
              {...hintProps(onHint, 'abandon')}
            >
              Abandonar
            </button>
            <span className="foot__hint foot__hint--keys">{shortcutHint}</span>
            <div className="foot__choices">
              {reject && (
                <button
                  ref={confirm.trigger('reject')}
                  type="button"
                  className="button button--secondary foot__reject"
                  disabled={busy}
                  onClick={() => (written ? confirm.ask('reject') : reject.onClick())}
                  {...hintProps(onHint, 'reject')}
                >
                  {reject.pending ? 'Enviando…' : reject.label}
                </button>
              )}
              {approve && (
                <button
                  ref={confirm.trigger('approve')}
                  type="button"
                  className={`button ${written ? 'button--secondary' : ''} foot__approve`}
                  disabled={busy}
                  onClick={() => (written ? confirm.ask('approve') : approve.onApprove())}
                  {...hintProps(onHint, 'approve')}
                >
                  {approve.approving ? 'Aprobando…' : approve.label}
                </button>
              )}
              <button
                className={`button ${approve && !written ? 'button--secondary' : ''} foot__primary`}
                disabled={busy || (Boolean(approve) && !written)}
                {...hintProps(onHint, 'answer')}
              >
                {sending ? 'Enviando…' : submitLabel}
              </button>
            </div>
          </div>
        )}
      </div>
    </form>
  )
}
