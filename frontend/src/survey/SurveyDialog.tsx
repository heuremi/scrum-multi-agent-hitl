import { useEffect, useId, useRef, useState, type SyntheticEvent } from 'react'
import { flushSync } from 'react-dom'
import { errorMessage } from '../api/client'
import ErrorAlert from '../ui/ErrorAlert'
import StatusBadge from '../ui/StatusBadge'
import type { Answered, SurveyFlow, SurveySession } from './model'
import { useQuestionnaire } from './queries'
import SurveyForm from './SurveyForm'
import Thanks from './Thanks'
import './survey.css'

type Props = {
  flow: SurveyFlow
  sessionId: string
  session: SurveySession
  /** The response of the session, once it is saved. */
  saved: Answered | undefined
  onConflict: () => void
  onClose: () => void
}

/** The closing survey of a session: it cannot be dismissed until the answers are saved. */
export default function SurveyDialog({ flow, sessionId, session, saved, onConflict, onClose }: Props) {
  const questionnaire = useQuestionnaire(flow)
  const [leaving, setLeaving] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const id = useId()
  const done = saved !== undefined
  // Without its questions there is nothing to answer, so it lets the person go.
  const closable = done || questionnaire.isError

  useEffect(() => {
    const element = dialog.current
    element?.showModal()
    // The title takes the focus, so no option looks chosen beforehand.
    title.current?.focus()
    return () => element?.close()
  }, [])

  // After saving, the title thanks the person: the focus moves there so it is announced.
  useEffect(() => {
    if (done) {
      title.current?.focus()
    }
  }, [done])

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

  // Escape only closes the survey once it is saved.
  function cancel(event: SyntheticEvent<HTMLDialogElement>) {
    event.preventDefault()
    if (closable) {
      leave()
    }
  }

  // Some browsers close a modal after repeated Escape presses even when cancel is prevented.
  function reopen() {
    if (!closable && dialog.current && !dialog.current.open) {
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
      aria-describedby={`${id}-about`}
      onCancel={cancel}
      onClose={reopen}
    >
      <header className="survey__head">
        <h2 ref={title} id={`${id}-title`} className="survey__title" tabIndex={-1}>
          {done ? 'Gracias por responder' : '¿Qué tal fue la sesión?'}
        </h2>
        <div id={`${id}-about`}>
          <p className="survey__session">
            <span>
              {session.flow}
              {session.key && (
                <>
                  {' · '}
                  <span className="survey__key">{session.key}</span>
                </>
              )}
            </span>
            {session.outcome && <StatusBadge {...session.outcome} />}
          </p>
          {!done && questionnaire.data?.instruction && (
            <p className="survey__instruction">{questionnaire.data.instruction}</p>
          )}
          {/* Holds the place of the instruction, so the questions do not jump when they arrive. */}
          {questionnaire.isPending && (
            <p className="survey__instruction survey__instruction--loading" aria-hidden="true">
              <span className="skeleton" />
              <span className="skeleton" style={{ width: '38%' }} />
            </p>
          )}
        </div>
      </header>
      {done ? (
        <Thanks saved={saved} onClose={leave} />
      ) : questionnaire.data ? (
        <SurveyForm flow={flow} sessionId={sessionId} questionnaire={questionnaire.data} onConflict={onConflict} />
      ) : questionnaire.isError ? (
        <>
          <div className="survey__body survey__failed">
            <ErrorAlert>No se pudo cargar la encuesta. {errorMessage(questionnaire.error)}</ErrorAlert>
          </div>
          <div className="survey__foot">
            <button type="button" className="button button--secondary" onClick={leave}>
              Cerrar
            </button>
            <button type="button" className="button" disabled={questionnaire.isFetching} onClick={() => questionnaire.refetch()}>
              {questionnaire.isFetching ? 'Reintentando…' : 'Reintentar'}
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="survey__body" aria-busy="true">
            <p className="visually-hidden" role="status">
              Cargando la encuesta…
            </p>
            {[62, 78, 54].map((width) => (
              <div key={width} className="question question--loading" aria-hidden="true">
                <span className="skeleton" style={{ width: `${width}%`, height: '1.25rem' }} />
                <span className="skeleton" style={{ height: '2.25rem' }} />
              </div>
            ))}
          </div>
          <div className="survey__foot survey__foot--end">
            <button type="button" className="button" disabled>
              Enviar respuestas
            </button>
          </div>
        </>
      )}
    </dialog>
  )
}
