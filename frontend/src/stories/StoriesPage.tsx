import { ApiError, errorMessage } from '../api/client'
import ErrorAlert from '../ui/ErrorAlert'
import Icon from '../ui/Icon'
import SessionSurvey from '../survey/SessionSurvey'
import StatusBadge from '../ui/StatusBadge'
import { useRunHistory } from './history'
import EmptyLine from './line/EmptyLine'
import Line from './line/Line'
import { isOpen, type Backlog, type StoryRun } from './model/backlog'
import { progressOf } from './model/progress'
import { badgeOf } from './model/status'
import { useBacklog } from './queries'
import StartForm from './StartForm'
import StoriesMeta from './StoriesMeta'
import './stories.css'

export default function StoriesPage() {
  const backlog = useBacklog()

  if (backlog.data?.run) {
    return (
      <div className="page stories">
        {backlog.isError && <ErrorAlert>No se pudo actualizar. {errorMessage(backlog.error)}</ErrorAlert>}
        <Generation key={backlog.data.run.id} backlog={backlog.data} run={backlog.data.run} />
      </div>
    )
  }
  if (backlog.data || (backlog.isError && backlog.error instanceof ApiError && backlog.error.status === 404)) {
    return <FirstGeneration />
  }
  return (
    <div className="page stories">
      <h1 className="page-title">Historias de usuario</h1>
      {backlog.isError ? (
        <div className="alert" role="alert">
          <Icon name="alert" />
          <p className="alert__text">No se pudo cargar el backlog. {errorMessage(backlog.error)}</p>
          <button type="button" className="button button--secondary" onClick={() => backlog.refetch()}>
            Volver a cargar
          </button>
        </div>
      ) : (
        <div className="detail-skeleton" aria-busy="true" aria-label="Cargando el backlog">
          <span className="skeleton" style={{ width: '14rem', height: '2.25rem' }} />
          <div className="card skeleton-card" style={{ height: '4rem' }} />
          <div className="card skeleton-card" style={{ height: '4rem' }} />
          <div className="card skeleton-card" style={{ height: '16rem' }} />
        </div>
      )}
    </div>
  )
}

function FirstGeneration() {
  return (
    <div className="page stories">
      <header className="stories-head">
        <div>
          <h1 className="page-title">Historias de usuario</h1>
          <p className="page-lede">
            El Product Owner lee el contexto, propone el Product Goal y escribe las historias; tú respondes lo que pregunta
            y apruebas, rechazas o pides cambios en cada una.
          </p>
        </div>
      </header>
      <StartForm />
      <EmptyLine />
    </div>
  )
}

function Generation({ backlog, run }: { backlog: Backlog; run: StoryRun }) {
  const history = useRunHistory(run)
  const progress = progressOf(run, history.turns, history.partial)

  return (
    <>
      <header className="stories-head">
        <div className="stories-head__title">
          <h1 className="page-title">Backlog del producto</h1>
          <StatusBadge {...badgeOf(run)} live />
        </div>
        <StoriesMeta backlog={backlog} run={run} />
      </header>
      {!run.mine && isOpen(run) && (
        <p className="notice">
          <Icon name="lock" />
          Esta generación la conduce otra máquina. Solo esa máquina puede responderla, reintentarla o abandonarla.
        </p>
      )}
      {/* The survey asks about the ceremony that generates the backlog, not about later runs. */}
      {run.mine && run.flow === 'generate' && run.status === 'finished' && (
        <SessionSurvey
          flow="user_stories"
          sessionId={run.id}
          session={{ flow: 'Historias de usuario', outcome: badgeOf(run) }}
        />
      )}
      <Line live={{ backlog, run, progress, history }} />
      {run.status === 'abandoned' && backlog.stories.length === 0 && (
        <section className="card stories-again" aria-labelledby="again-title">
          <div>
            <h2 className="card__title" id="again-title">
              Generar de nuevo
            </h2>
            <p className="muted">
              La generación se abandonó sin guardar historias. Empieza otra con la misma instrucción y el mismo contexto, o
              cámbialos.
            </p>
          </div>
          <StartForm previous={backlog} />
        </section>
      )}
    </>
  )
}
