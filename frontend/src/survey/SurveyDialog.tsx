import { useEffect, useId, useRef, useState, type CSSProperties, type SubmitEvent, type SyntheticEvent } from 'react'
import { flushSync } from 'react-dom'
import StatusBadge from '../ui/StatusBadge'
import LikertLine from './LikertLine'
import { SCALE, STATEMENTS, type Answers, type SurveySession } from './likert'
import './survey.css'

type Props = {
  session: SurveySession
  /** Marks the session as sample data. */
  sample?: boolean
  onClose: () => void
}

/** The closing survey of a session: it cannot be dismissed until the answers are sent. */
export default function SurveyDialog({ session, sample = false, onClose }: Props) {
  const [answers, setAnswers] = useState<Answers>({})
  const [sent, setSent] = useState(false)
  const [tried, setTried] = useState(false)
  const [leaving, setLeaving] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const id = useId()
  const pending = STATEMENTS.filter((statement) => answers[statement.id] === undefined)
  const answered = STATEMENTS.length - pending.length
  const complete = pending.length === 0

  useEffect(() => {
    const element = dialog.current
    element?.showModal()
    // The title takes the focus, so no option looks chosen beforehand.
    title.current?.focus()
    return () => element?.close()
  }, [])

  // After sending, the title thanks the person: the focus moves there so it is announced.
  useEffect(() => {
    if (sent) {
      title.current?.focus()
    }
  }, [sent])

  function send(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (complete) {
      setSent(true)
      return
    }
    // Draw the messages first, so the scroll below accounts for their height.
    flushSync(() => setTried(true))
    const option = dialog.current?.querySelector<HTMLInputElement>(`input[name="${id}-${pending[0].id}"]`)
    // Show the whole statement with its message, not just the option that takes the focus.
    option?.closest('fieldset')?.scrollIntoView({ block: 'nearest' })
    option?.focus({ preventScroll: true })
  }

  function again() {
    flushSync(() => {
      setAnswers({})
      setSent(false)
      setTried(false)
    })
    title.current?.focus()
  }

  // Fades out the way it came in; closes at once when nothing animates (reduced motion).
  function leave() {
    if (leaving) {
      return
    }
    flushSync(() => setLeaving(true))
    const running = dialog.current?.getAnimations?.({ subtree: true }) ?? []
    if (running.length === 0) {
      onClose()
      return
    }
    // Paused animations (a hidden tab) must not keep the survey open: close after 300ms anyway.
    let closed = false
    const close = () => {
      if (!closed) {
        closed = true
        onClose()
      }
    }
    Promise.all(running.map((animation) => animation.finished)).then(close, close)
    window.setTimeout(close, 300)
  }

  // Escape only closes the survey once it is sent.
  function cancel(event: SyntheticEvent<HTMLDialogElement>) {
    event.preventDefault()
    if (sent) {
      leave()
    }
  }

  // Some browsers close a modal after repeated Escape presses even when cancel is prevented.
  function reopen() {
    if (!sent && dialog.current && !dialog.current.open) {
      // Back in place without replaying the entrance.
      dialog.current.dataset.reopened = ''
      dialog.current.showModal()
    }
  }

  return (
    <dialog
      ref={dialog}
      className={`survey ${leaving ? 'survey--leaving' : ''}`.trim()}
      aria-labelledby={`${id}-title`}
      aria-describedby={`${id}-session`}
      onCancel={cancel}
      onClose={reopen}
    >
      <header className="survey__head">
        <h2 ref={title} id={`${id}-title`} className="survey__title" tabIndex={-1}>
          {sent ? 'Gracias por responder' : '¿Qué tal fue la sesión?'}
        </h2>
        <p id={`${id}-session`} className="survey__session">
          <span>
            {session.flow} · <span className="survey__key">{session.key}</span>
          </span>
          {session.outcome && <StatusBadge {...session.outcome} />}
          {sample && <span className="survey__sample">Datos de ejemplo</span>}
        </p>
      </header>
      {sent ? (
        <>
          <div className="survey__body survey__thanks">
            <dl className="survey__answers">
              {STATEMENTS.map((statement, index) => {
                const point = answers[statement.id] ?? 1
                return (
                  <div key={statement.id} className="survey__answer" style={{ '--i': index } as CSSProperties}>
                    <dt>{statement.text}</dt>
                    <dd>
                      {SCALE[point - 1]}
                      {/* Where the answer sits on the scale, at a glance and not clickable. */}
                      <span className="survey__mini" aria-hidden="true">
                        {SCALE.map((label, stop) => (
                          <span
                            key={label}
                            className={`survey__dot ${stop + 1 === point ? 'survey__dot--chosen' : ''}`.trim()}
                          />
                        ))}
                      </span>
                    </dd>
                  </div>
                )
              })}
            </dl>
            <p className="survey__note">Es una vista de prueba: tus respuestas no se guardaron.</p>
          </div>
          <div className="survey__foot">
            <button type="button" className="button button--secondary" onClick={again}>
              Responder de nuevo
            </button>
            <button type="button" className="button" onClick={leave}>
              Cerrar
            </button>
          </div>
        </>
      ) : (
        <form className="survey__form" onSubmit={send}>
          <div className="survey__body">
            {STATEMENTS.map((statement) => (
              <LikertLine
                key={statement.id}
                name={`${id}-${statement.id}`}
                statement={statement.text}
                value={answers[statement.id]}
                missing={tried && answers[statement.id] === undefined}
                onChange={(value) => setAnswers((current) => ({ ...current, [statement.id]: value }))}
              />
            ))}
          </div>
          <div className="survey__foot">
            <span className={`survey__count ${tried && !complete ? 'survey__count--missing' : ''}`.trim()} aria-live="polite">
              {tried && !complete
                ? pending.length === 1
                  ? `Falta «${pending[0].text}»`
                  : `Faltan ${pending.length} afirmaciones`
                : `${answered} de ${STATEMENTS.length} respondidas`}
            </span>
            <button className="button">
              Enviar respuestas
            </button>
          </div>
        </form>
      )}
    </dialog>
  )
}
