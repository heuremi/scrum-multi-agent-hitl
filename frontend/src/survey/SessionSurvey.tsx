import { useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { errorMessage } from '../api/client'
import Icon from '../ui/Icon'
import type { SurveyFlow, SurveySession } from './model'
import { MOMENT, useSurveyResponses } from './queries'
import SurveyDialog from './SurveyDialog'

type Props = {
  flow: SurveyFlow
  /** The id of the session that ended. */
  sessionId: string
  session: SurveySession
}

/** Asks the survey of a session that ended: it opens by itself until the session has answered. */
export default function SessionSurvey({ flow, sessionId, session }: Props) {
  const responses = useSurveyResponses(flow, sessionId)
  const [view, setView] = useState<'checking' | 'open' | 'closed'>('checking')
  const opener = useRef<HTMLButtonElement>(null)
  const saved = responses.data?.find((response) => response.moment === MOMENT)

  // Decided once, when the responses arrive: the survey then stays open while it saves and thanks.
  if (view === 'checking' && responses.data && !saved) {
    setView('open')
  }

  function close() {
    flushSync(() => setView('closed'))
    opener.current?.focus()
  }

  if (view === 'open') {
    return (
      <SurveyDialog
        flow={flow}
        sessionId={sessionId}
        session={session}
        saved={saved}
        onConflict={() => responses.refetch()}
        onClose={close}
      />
    )
  }
  if (view === 'closed' && !saved) {
    return (
      <p className="notice survey-pending">
        <Icon name="message" />
        <span>Falta responder la encuesta de esta sesión.</span>
        <button ref={opener} type="button" className="button button--secondary" onClick={() => setView('open')}>
          Responder la encuesta
        </button>
      </p>
    )
  }
  // Without knowing whether the session answered, the survey must not go by unnoticed.
  if (view === 'checking' && responses.isError) {
    return (
      <p className="notice survey-pending">
        <Icon name="alert" />
        <span>No se pudo comprobar si esta sesión ya respondió la encuesta. {errorMessage(responses.error)}</span>
        <button
          type="button"
          className="button button--secondary"
          disabled={responses.isFetching}
          onClick={() => responses.refetch()}
        >
          {responses.isFetching ? 'Reintentando…' : 'Reintentar'}
        </button>
      </p>
    )
  }
  return null
}
