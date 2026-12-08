import { Link } from 'react-router'
import { ApiError, errorMessage } from '../api/client'
import { useBacklog } from '../stories/queries'
import ErrorAlert from '../ui/ErrorAlert'
import Icon from '../ui/Icon'
import SessionSurvey from '../survey/SessionSurvey'
import StatusBadge from '../ui/StatusBadge'
import Agenda from './agenda/Agenda'
import { usePlanningHistory } from './history'
import { agendaOf } from './model/agenda'
import { isOpen, isPublished, type Sprint } from './model/planning'
import { badgeOf } from './model/status'
import PlanningMeta from './PlanningMeta'
import { useSprint } from './queries'
import StartForm from './StartForm'
import './planning.css'

export default function PlanningPage() {
  const sprint = useSprint()

  if (sprint.data) {
    return (
      <div className="page planning">
        {sprint.isError && <ErrorAlert>No se pudo actualizar. {errorMessage(sprint.error)}</ErrorAlert>}
        <SprintPlanning key={sprint.data.planning.id} sprint={sprint.data} />
      </div>
    )
  }
  if (sprint.isError && sprint.error instanceof ApiError && sprint.error.status === 404) {
    return <FirstPlanning />
  }
  return (
    <div className="page planning">
      <h1 className="page-title">Sprint planning</h1>
      {sprint.isError ? (
        <div className="alert" role="alert">
          <Icon name="alert" />
          <p className="alert__text">No se pudo cargar el sprint. {errorMessage(sprint.error)}</p>
          <button type="button" className="button button--secondary" onClick={() => sprint.refetch()}>
            Volver a cargar
          </button>
        </div>
      ) : (
        <PlanningSkeleton />
      )}
    </div>
  )
}

function FirstPlanning() {
  const backlog = useBacklog()
  if (backlog.isPending) {
    return (
      <div className="page planning">
        <h1 className="page-title">Sprint planning</h1>
        <PlanningSkeleton />
      </div>
    )
  }
  const neverGenerated = backlog.error instanceof ApiError && backlog.error.status === 404
  const kickoffMissing = neverGenerated || backlog.data?.kickoff_done === false

  return (
    <div className="page planning">
      <header className="planning-head planning-head--intro">
        <div>
          <h1 className="page-title">Sprint planning</h1>
          <p className="page-lede">
            El Product Owner y el Developer proponen el sprint paso a paso; tú apruebas o pides cambios en cada uno.
          </p>
        </div>
        {kickoffMissing ? <KickoffMissing /> : <StartForm />}
      </header>
      <Agenda />
    </div>
  )
}

/** The sprint planning starts from what the kickoff leaves: the Product Backlog and the Product Goal. */
function KickoffMissing() {
  return (
    <div className="notice">
      <Icon name="lock" />
      <p>
        <strong>Primero, la ceremonia de inicio</strong>
        <br />
        El sprint planning parte del Product Backlog y del Product Goal que deja la ceremonia de inicio. Termina la
        generación de historias y vuelve aquí. <Link to="/stories">Ir a Historias de usuario</Link>
      </p>
    </div>
  )
}

function SprintPlanning({ sprint }: { sprint: Sprint }) {
  const { planning } = sprint
  const history = usePlanningHistory(planning)
  const agenda = agendaOf(planning, history.turns, history.partial)

  return (
    <>
      <header className="planning-head">
        <div>
          <div className="planning-head__title">
            <h1 className="detail-key">Sprint {sprint.number}</h1>
            <StatusBadge {...badgeOf(planning)} live />
          </div>
        </div>
        <PlanningMeta planning={planning} />
      </header>
      {!planning.mine && isOpen(planning) && (
        <p className="notice">
          <Icon name="lock" />
          Este planning lo conduce otra máquina. Solo esa máquina puede responderlo, reintentarlo o abandonarlo.
        </p>
      )}
      {planning.mine && planning.status === 'finished' && (
        <SessionSurvey
          flow="sprint_planning"
          sessionId={planning.id}
          session={{ flow: 'Sprint planning', key: `Sprint ${sprint.number}`, outcome: badgeOf(planning) }}
        />
      )}
      <Agenda sprint={sprint} agenda={agenda} history={history} />
      {!isOpen(planning) && (
        <section className="card planning-next" aria-labelledby="next-title">
          <div>
            <h2 className="card__title" id="next-title">
              {isPublished(planning) ? 'Siguiente sprint' : 'Otro planning'}
            </h2>
            {sprint.pending_tasks.length === 0 && (
              <p className="muted">
                {isPublished(planning)
                  ? `Empieza el planning del Sprint ${sprint.number + 1}.`
                  : `Empieza de nuevo el planning del Sprint ${sprint.number}.`}
              </p>
            )}
          </div>
          {sprint.pending_tasks.length > 0 ? (
            <SprintUnfinished tasks={sprint.pending_tasks} />
          ) : (
            <StartForm previous={planning} />
          )}
        </section>
      )}
    </>
  )
}

/** A new sprint is planned once every task of the sprint en curso is completed. */
function SprintUnfinished({ tasks }: { tasks: string[] }) {
  return (
    <div className="notice">
      <Icon name="lock" />
      <p>
        <strong>Primero, termina el sprint en curso</strong>
        <br />
        El planning del sprint siguiente empieza cuando todas las tareas del sprint en curso están completadas. Faltan:{' '}
        {tasks.join(', ')}. <Link to="/tasks">Ir a Desarrollo de tareas</Link>
      </p>
    </div>
  )
}

function PlanningSkeleton() {
  return (
    <div className="detail-skeleton" aria-busy="true" aria-label="Cargando el planning">
      <span className="skeleton" style={{ width: '12rem', height: '2.25rem' }} />
      <div className="card skeleton-card" style={{ height: '6rem' }} />
      <div className="card skeleton-card" style={{ height: '6rem' }} />
      <div className="card skeleton-card" style={{ height: '14rem' }} />
    </div>
  )
}
