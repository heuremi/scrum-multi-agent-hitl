import { useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import SurveyDialog from './SurveyDialog'
import type { SurveySession } from './likert'

const SAMPLE_SESSION: SurveySession = {
  flow: 'Desarrollo de tareas',
  key: 'SCRUM-18',
  outcome: { tone: 'completed', label: 'Terminado', note: 'Completado' },
}

/** Test route for the survey mockup: it is not in the menu and saves nothing. */
export default function SurveyPage() {
  const [open, setOpen] = useState(true)
  const opener = useRef<HTMLButtonElement>(null)

  function close() {
    flushSync(() => setOpen(false))
    opener.current?.focus()
  }

  return (
    <div className="page">
      <div>
        <h1 className="page-title">Encuesta de la sesión</h1>
        <p className="page-lede">
          Vista de prueba de la encuesta que se responderá al terminar una sesión. Usa datos de ejemplo y no guarda las
          respuestas.
        </p>
      </div>
      {open ? (
        <SurveyDialog session={SAMPLE_SESSION} sample onClose={close} />
      ) : (
        <div>
          <button ref={opener} type="button" className="button" onClick={() => setOpen(true)}>
            Abrir la encuesta
          </button>
        </div>
      )}
    </div>
  )
}
