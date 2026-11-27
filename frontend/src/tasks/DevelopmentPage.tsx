import { Fragment, useRef, useState, type KeyboardEvent, type ReactNode, type SubmitEvent } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router'
import { ApiError, errorMessage } from '../api/client'
import Icon from '../ui/Icon'
import Markdown from '../ui/Markdown'
import { POLL_MS, useAbandon, useAnswer, useDevelopment, useRetry, useStartDevelopment } from './queries'
import { ActivityGroup, ActivityList, ActivityNote, ActivityToggle } from './Activity'
import { useDevelopmentEvents, useSteps, type AgentEvent, type Step } from './events'
import StatusBadge from './StatusBadge'
import StatusMap from './StatusMap'
import { actionsOf, isOpen, outcomeLabel, statusLabel, type Action, type Development } from './status'
import './tasks.css'

type Hint = (action: Action | null) => void

export default function DevelopmentPage() {
  const { key = '' } = useParams()
  const development = useDevelopment(key)

  if (development.data && development.data.task_key !== key) {
    return <Navigate to={`/tasks/${development.data.task_key}`} replace />
  }

  return (
    <div className="page">
      <nav className="crumbs" aria-label="Ruta">
        <Link to="/tasks">Desarrollo de tareas</Link>
        <span aria-hidden="true">/</span>
        <span aria-current="page">{key}</span>
      </nav>
      {development.data ? (
        <>
          {development.isError && <ErrorAlert>No se pudo actualizar. {errorMessage(development.error)}</ErrorAlert>}
          <Detail key={development.data.id} development={development.data} />
        </>
      ) : development.isError ? (
        <>
          <h1 className="detail-key">{key}</h1>
          <ErrorAlert>{errorMessage(development.error)}</ErrorAlert>
          <div className="recovery">
            {development.error instanceof ApiError && development.error.status === 404 && <StartHere taskKey={key} />}
            <Link to="/tasks">Volver a la lista</Link>
          </div>
        </>
      ) : (
        <DetailSkeleton />
      )}
    </div>
  )
}

function StartHere({ taskKey }: { taskKey: string }) {
  const start = useStartDevelopment()
  const navigate = useNavigate()

  return (
    <>
      <button
        type="button"
        className="button"
        disabled={start.isPending}
        onClick={() =>
          start.mutate(taskKey, {
            onSuccess: (development) => navigate(`/tasks/${development.task_key}`, { replace: true }),
          })
        }
      >
        {start.isPending ? 'Iniciando…' : `Iniciar desarrollo de ${taskKey}`}
      </button>
      {start.isError && <ErrorAlert>No se pudo iniciar. {errorMessage(start.error)}</ErrorAlert>}
    </>
  )
}

type Tab = 'conversation' | 'activity'

function Detail({ development }: { development: Development }) {
  const [hint, setHint] = useState<Action | null>(null)
  const [tab, setTab] = useState<Tab>('conversation')
  const history = useSteps(development.id)
  const events = useDevelopmentEvents(development.task_key, development.mine, development.status, history.align)
  const { steps } = history
  const live = development.mine && development.status === 'running'

  return (
    <>
      <header className="detail-head">
        <h1 className="detail-key">{development.task_key}</h1>
        <StatusBadge development={development} />
      </header>
      {!development.mine && isOpen(development) && (
        <p className="notice">
          <Icon name="lock" />
          Este desarrollo corre en otra máquina. Solo esa máquina puede responderlo, reintentarlo o abandonarlo.
        </p>
      )}
      <section className="card map-card" aria-labelledby="map-title">
        <header className="card__head">
          <h2 className="card__title" id="map-title">
            Recorrido del desarrollo
          </h2>
          <span className="card__hint">{mapHint(development)}</span>
        </header>
        <StatusMap development={development} highlight={hint} />
      </section>
      <div className="detail-grid">
        <section className="card conversation-card">
          <Tabs tab={tab} onChange={setTab} count={development.mine ? events.length : null} live={live} />
          <div
            className="conversation"
            role="tabpanel"
            id="panel-conversation"
            aria-labelledby="tab-conversation"
            tabIndex={0}
            hidden={tab !== 'conversation'}
          >
            <Conversation
              development={development}
              events={events}
              steps={steps}
              partial={history.partial}
              onHint={setHint}
              onAnswered={(answer) => history.answered(development.question ?? '', answer, events.length)}
              onRetried={() => history.retried(events.length)}
            />
          </div>
          <div
            className="conversation"
            role="tabpanel"
            id="panel-activity"
            aria-labelledby="tab-activity"
            tabIndex={0}
            hidden={tab !== 'activity'}
          >
            <ActivityPanel development={development} events={events} live={live} />
          </div>
        </section>
        <Details development={development} />
      </div>
    </>
  )
}

const TABS: Tab[] = ['conversation', 'activity']

function Tabs({
  tab,
  onChange,
  count,
  live,
}: {
  tab: Tab
  onChange: (tab: Tab) => void
  count: number | null
  live: boolean
}) {
  function move(event: KeyboardEvent<HTMLDivElement>) {
    const index = TABS.indexOf(tab)
    const next: Tab | undefined = {
      ArrowRight: TABS[(index + 1) % TABS.length],
      ArrowLeft: TABS[(index + TABS.length - 1) % TABS.length],
      Home: TABS[0],
      End: TABS[TABS.length - 1],
    }[event.key]
    if (next) {
      event.preventDefault()
      onChange(next)
      document.getElementById(`tab-${next}`)?.focus()
    }
  }

  return (
    <div className="tabs" role="tablist" aria-label="Desarrollo" onKeyDown={move}>
      {TABS.map((name) => (
        <button
          key={name}
          type="button"
          role="tab"
          id={`tab-${name}`}
          className="tabs__tab"
          aria-selected={tab === name}
          aria-controls={`panel-${name}`}
          tabIndex={tab === name ? 0 : -1}
          onClick={() => onChange(name)}
        >
          {name === 'conversation' ? (
            'Conversación'
          ) : (
            <>
              {live && <span className="live__dot" aria-hidden="true" />}
              Actividad
              {count !== null && <span className="tabs__count">{count}</span>}
            </>
          )}
        </button>
      ))}
    </div>
  )
}

function ActivityPanel({ development, events, live }: { development: Development; events: AgentEvent[]; live: boolean }) {
  if (!development.mine) {
    return <SystemNote>Las actividades del Developer solo se ven en la máquina que corre el desarrollo.</SystemNote>
  }
  if (events.length) {
    return <ActivityList events={events} live={live} />
  }
  if (development.status === 'running') {
    return <SystemNote live>Esperando la primera actividad del Developer…</SystemNote>
  }
  return <SystemNote>No hay actividades guardadas. Se pierden al cerrar la API.</SystemNote>
}

function mapHint(development: Development): string {
  if (actionsOf(development).length) {
    return 'Las líneas encendidas son lo que puedes hacer ahora.'
  }
  if (development.status === 'running') {
    return `Se consulta cada ${POLL_MS / 1000} s hasta que cambie.`
  }
  if (!development.mine && isOpen(development)) {
    return 'Solo lectura: corre en otra máquina.'
  }
  return ''
}

type Turns = {
  development: Development
  events: AgentEvent[]
  steps: Step[]
  partial: boolean
  onHint: Hint
  onAnswered: (answer: string) => void
  onRetried: () => void
}

function Conversation({ development, events, steps, partial, onHint, onAnswered, onRetried }: Turns) {
  const last = steps.length - 1
  const activityOf = (index: number) =>
    events.slice(steps[index].start, index < last ? steps[index + 1].start : events.length)
  const noteOf = (index: number) => (partial && index === 0 ? 'Puede incluir pasos que esta página no vio.' : undefined)

  return (
    <>
      {steps.slice(0, last).map((step, index) => (
        <Fragment key={index}>
          {step.question ? (
            <DeveloperMessage label="Pregunta" text={step.question} events={activityOf(index)} note={noteOf(index)} />
          ) : (
            activityOf(index).length > 0 && <ActivityGroup events={activityOf(index)} note={noteOf(index)} />
          )}
          {step.answer && <YourAnswer text={step.answer} />}
          {step.stopped && <SystemNote>El paso se cortó y lo reintentaste.</SystemNote>}
        </Fragment>
      ))}
      <Output
        key={last}
        development={development}
        activity={activityOf(last)}
        note={noteOf(last)}
        onHint={onHint}
        onAnswered={onAnswered}
        onRetried={onRetried}
      />
    </>
  )
}

function Output({
  development,
  activity,
  note,
  onHint,
  onAnswered,
  onRetried,
}: Omit<Turns, 'events' | 'steps' | 'partial'> & { activity: AgentEvent[]; note?: string }) {
  const group = activity.length > 0 && (
    <ActivityGroup events={activity} live={development.mine && development.status === 'running'} note={note} />
  )
  switch (development.status) {
    case 'running':
      return (
        <>
          {group}
          <SystemNote live>El Developer está trabajando… Esta página se actualiza sola cuando termine el paso.</SystemNote>
        </>
      )
    case 'waiting':
      return (
        <>
          <DeveloperMessage label="Pregunta" text={development.question ?? ''} events={activity} note={note} />
          {development.mine ? (
            <AnswerForm development={development} onHint={onHint} onAnswered={onAnswered} />
          ) : (
            <SystemNote>La respuesta se da desde la máquina donde corre este desarrollo.</SystemNote>
          )}
        </>
      )
    case 'stopped':
      return (
        <>
          {group}
          <SystemNote>
            El paso se cortó: falló mientras el Developer trabajaba o se cerró la API.{' '}
            {development.mine
              ? 'Reintentar repite el paso que se cortó.'
              : 'La máquina que lo inició puede reintentarlo.'}
          </SystemNote>
          {development.mine && <StoppedActions development={development} onHint={onHint} onRetried={onRetried} />}
        </>
      )
    case 'finished':
      return development.summary ? (
        <Summary text={development.summary} events={activity} note={note} />
      ) : (
        <>
          {group}
          <SystemNote>Resultado: {outcomeLabel(development.outcome)}.</SystemNote>
        </>
      )
    case 'abandoned':
      return (
        <>
          {group}
          <SystemNote>
            Se abandonó este desarrollo. Puedes <Link to="/tasks">iniciar otro desde la lista</Link>.
          </SystemNote>
        </>
      )
  }
}

function DeveloperMessage({
  label,
  text,
  events,
  note,
}: {
  label: string
  text: string
  events: AgentEvent[]
  note?: string
}) {
  const [open, setOpen] = useState(false)
  return (
    <article className="message">
      <span className="avatar" aria-hidden="true">
        D
      </span>
      <div className="message__main">
        <div className="message__who">
          <strong>Developer</strong>
          <span>{label}</span>
          {events.length > 0 && <ActivityToggle count={events.length} open={open} onToggle={() => setOpen(!open)} />}
        </div>
        {open && note && <ActivityNote>{note}</ActivityNote>}
        {open && <ActivityList events={events} bounded />}
        <div className="message__body">
          <Markdown>{text}</Markdown>
        </div>
      </div>
    </article>
  )
}

function Summary({ text, events, note }: { text: string; events: AgentEvent[]; note?: string }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="summary">
      <div className="summary__head">
        <h3 className="summary__title">Resumen</h3>
        {events.length > 0 && <ActivityToggle count={events.length} open={open} onToggle={() => setOpen(!open)} />}
      </div>
      {open && note && <ActivityNote>{note}</ActivityNote>}
      {open && <ActivityList events={events} bounded />}
      <div className="message__body">
        <Markdown>{text}</Markdown>
      </div>
    </div>
  )
}

function YourAnswer({ text }: { text: string }) {
  return (
    <article className="message">
      <span className="avatar avatar--you" aria-hidden="true">
        Tú
      </span>
      <div className="message__main">
        <p className="message__who">
          <strong>Tú</strong>
          <span>Respuesta</span>
        </p>
        <p className="message__answer">{text}</p>
      </div>
    </article>
  )
}

function SystemNote({ live = false, children }: { live?: boolean; children: ReactNode }) {
  return (
    <p className="system-note" role={live ? 'status' : undefined}>
      {live && <span className="live__dot" aria-hidden="true" />}
      <span>{children}</span>
    </p>
  )
}

function hintProps(onHint: Hint, action: Action) {
  return {
    onMouseEnter: () => onHint(action),
    onMouseLeave: () => onHint(null),
    onFocus: () => onHint(action),
    onBlur: () => onHint(null),
  }
}

function AnswerForm({
  development,
  onHint,
  onAnswered,
}: {
  development: Development
  onHint: Hint
  onAnswered: (answer: string) => void
}) {
  const [answer, setAnswer] = useState('')
  const [missing, setMissing] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const input = useRef<HTMLTextAreaElement>(null)
  const send = useAnswer(development.task_key)
  const abandon = useAbandon(development.task_key)
  const busy = send.isPending || abandon.isPending
  const failed = send.error ?? abandon.error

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
    const text = answer.trim()
    send.mutate(text, { onSuccess: () => onAnswered(text) })
  }

  function sendWithKeys(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      submit()
    }
  }

  return (
    <form className="reply" onSubmit={submit}>
      <span className="avatar avatar--you" aria-hidden="true">
        Tú
      </span>
      <div className="reply__box">
        <label className="visually-hidden" htmlFor="answer">
          Tu respuesta
        </label>
        <textarea
          ref={input}
          id="answer"
          className="reply__input"
          value={answer}
          onChange={(event) => {
            setAnswer(event.target.value)
            setMissing(false)
          }}
          onKeyDown={sendWithKeys}
          placeholder="Escribe tu respuesta al Developer"
          rows={3}
          disabled={busy}
          aria-invalid={missing || undefined}
          aria-describedby={missing ? 'answer-missing' : undefined}
        />
        {missing && (
          <p className="reply__missing" id="answer-missing">
            Escribe una respuesta antes de enviarla.
          </p>
        )}
        {failed && <ErrorAlert>{errorMessage(failed)}</ErrorAlert>}
        {confirming ? (
          <ConfirmAbandon
            taskKey={development.task_key}
            pending={abandon.isPending}
            onCancel={() => {
              setConfirming(false)
              onHint(null)
            }}
            onConfirm={() => abandon.mutate()}
            hint={hintProps(onHint, 'abandon')}
          />
        ) : (
          <div className="foot">
            <button
              type="button"
              className="button button--quiet-danger"
              disabled={busy}
              onClick={() => setConfirming(true)}
              {...hintProps(onHint, 'abandon')}
            >
              Abandonar
            </button>
            <span className="foot__hint">Ctrl + Enter para enviar</span>
            <button className="button foot__primary" disabled={busy} {...hintProps(onHint, 'answer')}>
              {send.isPending ? 'Enviando…' : 'Responder'}
            </button>
          </div>
        )}
      </div>
    </form>
  )
}

function StoppedActions({
  development,
  onHint,
  onRetried,
}: {
  development: Development
  onHint: Hint
  onRetried: () => void
}) {
  const [confirming, setConfirming] = useState(false)
  const retry = useRetry(development.task_key)
  const abandon = useAbandon(development.task_key)
  const busy = retry.isPending || abandon.isPending
  const failed = retry.error ?? abandon.error

  return (
    <div className="actions-box">
      {failed && <ErrorAlert>{errorMessage(failed)}</ErrorAlert>}
      {confirming ? (
        <ConfirmAbandon
          taskKey={development.task_key}
          pending={abandon.isPending}
          onCancel={() => {
            setConfirming(false)
            onHint(null)
          }}
          onConfirm={() => abandon.mutate()}
          hint={hintProps(onHint, 'abandon')}
        />
      ) : (
        <div className="foot">
          <button
            type="button"
            className="button button--quiet-danger"
            disabled={busy}
            onClick={() => setConfirming(true)}
            {...hintProps(onHint, 'abandon')}
          >
            Abandonar
          </button>
          <button
            type="button"
            className="button foot__primary"
            disabled={busy}
            onClick={() => retry.mutate(undefined, { onSuccess: onRetried })}
            {...hintProps(onHint, 'retry')}
          >
            {retry.isPending ? 'Reintentando…' : 'Reintentar'}
          </button>
        </div>
      )}
    </div>
  )
}

function ConfirmAbandon({
  taskKey,
  pending,
  onCancel,
  onConfirm,
  hint,
}: {
  taskKey: string
  pending: boolean
  onCancel: () => void
  onConfirm: () => void
  hint: ReturnType<typeof hintProps>
}) {
  return (
    <div className="foot foot--confirm" role="group" aria-label="Confirmar abandono">
      <p className="foot__question">
        ¿Abandonar el desarrollo de {taskKey}? Se cierra sin terminar; después puedes iniciar otro.
      </p>
      <button type="button" className="button button--secondary" onClick={onCancel} disabled={pending} autoFocus>
        Cancelar
      </button>
      <button type="button" className="button button--danger" onClick={onConfirm} disabled={pending} {...hint}>
        {pending ? 'Abandonando…' : 'Sí, abandonar'}
      </button>
    </div>
  )
}

function Details({ development }: { development: Development }) {
  return (
    <aside className="card details" aria-labelledby="details-title">
      <h2 className="card__title" id="details-title">
        Detalles
      </h2>
      <dl>
        <dt>Estado</dt>
        <dd>{statusLabel(development)}</dd>
        {development.status === 'finished' && (
          <>
            <dt>Resultado</dt>
            <dd>{outcomeLabel(development.outcome)}</dd>
          </>
        )}
        <dt>Máquina</dt>
        <dd>{development.mine ? 'Esta máquina' : 'Otra máquina'}</dd>
        <dt>Desarrollo</dt>
        <dd className="mono" title={development.id}>
          {development.id.slice(0, 8)}
        </dd>
      </dl>
      {isOpen(development) && (
        <p className="details__note">
          {development.mine
            ? 'Solo esta máquina puede responder, reintentar o abandonar este desarrollo: aquí están la carpeta de trabajo y la sesión de OpenCode.'
            : 'Solo la máquina que lo inició puede continuarlo, porque ahí están la carpeta de trabajo y la sesión de OpenCode.'}
        </p>
      )}
    </aside>
  )
}

function ErrorAlert({ children }: { children: ReactNode }) {
  return (
    <div className="alert" role="alert">
      <Icon name="alert" />
      <p className="alert__text">{children}</p>
    </div>
  )
}

function DetailSkeleton() {
  return (
    <div className="detail-skeleton" aria-busy="true" aria-label="Cargando el desarrollo">
      <span className="skeleton" style={{ width: '12rem', height: '2.25rem' }} />
      <div className="card skeleton-card" style={{ height: '17rem' }} />
      <div className="card skeleton-card" style={{ height: '12rem' }} />
    </div>
  )
}
