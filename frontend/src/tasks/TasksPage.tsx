import { useRef, useState, type SubmitEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { errorMessage } from '../api/client'
import Icon from '../ui/Icon'
import { useSprintInProgress, useStartDevelopment, useTasks } from './queries'
import StatusBadge from '../ui/StatusBadge'
import { badgeOf, isOpen, isRunning, stageIndex, stageLabel, toneOf, type Task } from './status'
import './tasks.css'

export default function TasksPage() {
  const tasks = useTasks()

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1 className="page-title">Desarrollo de tareas</h1>
          <p className="page-lede">El Developer desarrolla una tarea de Jira y tú revisas cada paso.</p>
        </div>
        <Start />
      </header>
      {tasks.data && <OwnDevelopment tasks={tasks.data} />}
      {tasks.isPending && <TableSkeleton />}
      {tasks.isError && (
        <div className="alert" role="alert">
          <Icon name="alert" />
          <p className="alert__text">No se pudo cargar la lista. {errorMessage(tasks.error)}</p>
          <button type="button" className="button button--secondary" onClick={() => tasks.refetch()}>
            Volver a cargar
          </button>
        </div>
      )}
      {tasks.data && (tasks.data.length ? <TaskTable tasks={tasks.data} /> : <EmptyList />)}
    </div>
  )
}

/** The form, or the way to the sprint planning when no sprint is planned yet. */
function Start() {
  const sprint = useSprintInProgress()
  return sprint.data?.number === null ? <SprintMissing /> : <StartForm />
}

/** The development starts from the tasks the sprint planning publishes. */
function SprintMissing() {
  return (
    <div className="notice">
      <Icon name="lock" />
      <p>
        <strong>Primero, el sprint planning</strong>
        <br />
        El desarrollo parte de las tareas que publica el sprint planning. Planifica el sprint y vuelve aquí.{' '}
        <Link to="/planning">Ir a Sprint planning</Link>
      </p>
    </div>
  )
}

function StartForm() {
  const [key, setKey] = useState('')
  const [missing, setMissing] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const start = useStartDevelopment()
  const navigate = useNavigate()

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!key.trim()) {
      setMissing(true)
      input.current?.focus()
      return
    }
    start.mutate(key.trim(), { onSuccess: (development) => navigate(`/tasks/${development.task_key}`) })
  }

  return (
    <form className="start" onSubmit={submit} noValidate>
      <label className="field">
        <span className="field__label">Key de la tarea</span>
        <input
          ref={input}
          className="input input--key"
          value={key}
          onChange={(event) => {
            setKey(event.target.value)
            setMissing(false)
          }}
          placeholder="SCRUM-25"
          autoComplete="off"
          spellCheck={false}
          aria-invalid={missing || undefined}
          aria-describedby={missing ? 'key-missing' : undefined}
        />
      </label>
      <button className="button" disabled={start.isPending}>
        {start.isPending ? 'Iniciando…' : 'Iniciar desarrollo'}
      </button>
      {missing && (
        <p className="start__missing" id="key-missing">
          Escribe la key de una tarea de Jira, por ejemplo SCRUM-25.
        </p>
      )}
      {start.isError && (
        <div className="alert start__error" role="alert">
          <Icon name="alert" />
          <p className="alert__text">No se pudo iniciar. {errorMessage(start.error)}</p>
        </div>
      )}
    </form>
  )
}

const OWN = {
  running: { text: 'El Developer está trabajando en esta máquina.', link: 'Ver' },
  waiting: { text: 'El Developer te hizo una pregunta.', link: 'Responder' },
  stopped: { text: 'El paso se cortó: puedes reintentarlo o abandonar el desarrollo.', link: 'Ver y reintentar' },
}

function OwnDevelopment({ tasks }: { tasks: Task[] }) {
  const own = tasks.find((task) => task.development.mine && isOpen(task.development))
  if (!own) {
    return null
  }
  const status = own.development.status as keyof typeof OWN
  return (
    <section className={`own own--${status}`} aria-label="Tu desarrollo abierto">
      <span className="own__key">{own.key}</span>
      <StatusBadge {...badgeOf(own.development)} />
      <p className="own__text">{OWN[status].text}</p>
      <Link className="own__link" to={`/tasks/${own.key}`}>
        {OWN[status].link}
        <Icon name="chevron-right" />
      </Link>
    </section>
  )
}

const RANK = (task: Task) => (task.development.mine && isOpen(task.development) ? 0 : isOpen(task.development) ? 1 : 2)

const ROW_ACTION: Record<string, string> = { waiting: 'Responder', stopped: 'Reintentar' }

function TaskTable({ tasks }: { tasks: Task[] }) {
  const rows = [...tasks].sort((a, b) => RANK(a) - RANK(b))
  const polling = tasks.some((task) => isRunning(task.development))
  return (
    <section className="card table-card" aria-labelledby="tasks-title">
      <header className="card__head">
        <h2 className="card__title" id="tasks-title">
          Desarrollos
        </h2>
        <span className="muted">
          {tasks.length} {tasks.length === 1 ? 'tarea' : 'tareas'}
        </span>
        {polling && (
          <span className="live">
            <span className="live__dot" aria-hidden="true" />
            Actualizando cada 2 s mientras hay algo en curso
          </span>
        )}
      </header>
      <table className="tasks-table">
        <thead>
          <tr>
            <th scope="col">Tarea</th>
            <th scope="col">Estado</th>
            <th scope="col">Máquina</th>
            <th scope="col">Tarea hecha</th>
            <th scope="col">
              <span className="visually-hidden">Acción</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ key, done, development }) => {
            const yours = development.mine && development.status === 'waiting'
            return (
              <tr key={key} className={yours ? 'is-yours' : undefined}>
                <td>
                  <Link className="row-link" to={`/tasks/${key}`}>
                    {key}
                  </Link>
                </td>
                <td className="cell-status">
                  <StatusBadge {...badgeOf(development)} />
                  {stageIndex(development) >= 0 && toneOf(development) !== 'completed' && (
                    <span className="cell-stage">Etapa: {stageLabel(development)}</span>
                  )}
                </td>
                <td className="cell-machine">
                  {development.mine ? (
                    'Esta máquina'
                  ) : (
                    <span className="other-machine">
                      Otra máquina
                      <span className="readonly">
                        <Icon name="lock" />
                        Solo lectura
                      </span>
                    </span>
                  )}
                </td>
                <td className="cell-done" data-label="Tarea hecha">
                  {done ? <strong>Sí</strong> : 'No'}
                </td>
                <td className="cell-action" aria-hidden="true">
                  <span className="row-action">
                    {(development.mine && ROW_ACTION[development.status]) || 'Ver'}
                    <Icon name="chevron-right" />
                  </span>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}

function EmptyList() {
  return (
    <section className="card empty">
      <h2 className="card__title">Todavía no hay desarrollos</h2>
      <p>
        Escribe arriba la key de una tarea de Jira, por ejemplo SCRUM-25, y pulsa Iniciar desarrollo. El Developer
        prepara el repositorio, propone un plan y te pide que lo revises.
      </p>
    </section>
  )
}

function TableSkeleton() {
  return (
    <section className="card table-card" aria-busy="true" aria-label="Cargando desarrollos">
      <div className="card__head">
        <span className="skeleton" style={{ width: '7rem' }} />
      </div>
      {[0, 1, 2, 3].map((row) => (
        <div className="skeleton-row" key={row}>
          <span className="skeleton" style={{ width: '5rem' }} />
          <span className="skeleton" style={{ width: '10rem' }} />
          <span className="skeleton" style={{ width: '7rem' }} />
        </div>
      ))}
    </section>
  )
}
