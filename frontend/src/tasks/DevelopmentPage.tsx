import { Fragment, useState, type KeyboardEvent } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router'
import { ApiError, errorMessage } from '../api/client'
import ErrorAlert from '../ui/ErrorAlert'
import Icon from '../ui/Icon'
import Markdown from '../ui/Markdown'
import ReplyForm from '../ui/ReplyForm'
import RetryActions from '../ui/RetryActions'
import StatusBadge from '../ui/StatusBadge'
import SystemNote from '../ui/SystemNote'
import YourAnswer from '../ui/YourAnswer'
import { POLL_MS, useAbandon, useAnswer, useDevelopment, useRetry, useStartDevelopment } from './queries'
import { ActivityGroup, ActivityList, ActivityToggle } from './Activity'
import { askedPairs } from './asked'
import DeveloperQuestions from './DeveloperQuestions'
import { stepsOf, useDevelopmentEvents, type AgentEvent, type Step } from './events'
import StageRail from './StageRail'
import StatusMap from './StatusMap'
import {
  actionsOf,
  APPROVAL,
  asksApproval,
  badgeOf,
  isOpen,
  outcomeLabel,
  pullRequestLabel,
  questionText,
  statusLabel,
  type Action,
  type Development,
} from './status'
import '../ui/questions.css'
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
  const events = useDevelopmentEvents(development.task_key, development.status)
  const steps = stepsOf(events)
  const activity = steps.flatMap((step) => step.activity)
  const live = development.status === 'running'

  return (
    <>
      <header className="detail-head">
        <h1 className="detail-key">{development.task_key}</h1>
        <StatusBadge {...badgeOf(development)} live />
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
        <section className="card conversation-card" aria-labelledby="conversation-title">
          {/* the tabs are the visible head; this names the card so «Resumen» hangs from it */}
          <h2 className="visually-hidden" id="conversation-title">
            Conversación con el Developer
          </h2>
          <Tabs tab={tab} onChange={setTab} count={activity.length} live={live} />
          <div
            className="conversation"
            role="tabpanel"
            id="panel-conversation"
            aria-labelledby="tab-conversation"
            tabIndex={0}
            hidden={tab !== 'conversation'}
          >
            <Conversation development={development} steps={steps} onHint={setHint} />
          </div>
          <div
            className="conversation"
            role="tabpanel"
            id="panel-activity"
            aria-labelledby="tab-activity"
            tabIndex={0}
            hidden={tab !== 'activity'}
          >
            <ActivityPanel development={development} events={activity} live={live} />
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
  count: number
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
              <span className="tabs__count">{count}</span>
            </>
          )}
        </button>
      ))}
    </div>
  )
}

function ActivityPanel({ development, events, live }: { development: Development; events: AgentEvent[]; live: boolean }) {
  if (events.length) {
    return <ActivityList events={events} live={live} />
  }
  if (development.status === 'running') {
    return <SystemNote live>Esperando la primera actividad del Developer…</SystemNote>
  }
  return <SystemNote>No hay actividades guardadas.</SystemNote>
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

function Conversation({ development, steps, onHint }: { development: Development; steps: Step[]; onHint: Hint }) {
  const last = steps.length - 1
  // the stream already brought the question that waits for an answer
  const asked = last > 0 && steps[last - 1].question !== undefined && steps[last - 1].answer === undefined

  return (
    <>
      {steps.slice(0, last).map((step, index) => (
        <Fragment key={index}>
          {step.question ? (
            <DeveloperMessage label="Pregunta" text={questionText(step.question)} events={step.activity} />
          ) : (
            step.activity.length > 0 && <ActivityGroup events={step.activity} />
          )}
          {step.answer && <Answer text={step.answer} />}
          {step.stopped && <SystemNote>El paso se cortó y lo reintentaste.</SystemNote>}
        </Fragment>
      ))}
      <Output key={last} development={development} activity={steps[last].activity} asked={asked} onHint={onHint} />
    </>
  )
}

function Output({
  development,
  activity,
  asked,
  onHint,
}: {
  development: Development
  activity: AgentEvent[]
  asked: boolean
  onHint: Hint
}) {
  const group = activity.length > 0 && (
    <ActivityGroup events={activity} live={development.status === 'running'} />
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
          {!asked && (
            <DeveloperMessage label="Pregunta" text={questionText(development.question ?? '')} events={activity} />
          )}
          {development.questions.length > 0 ? (
            <DeveloperQuestions
              key={JSON.stringify(development.questions)}
              development={development}
              abandonQuestion={abandonQuestion(development.task_key)}
              onHint={onHint}
            />
          ) : development.mine ? (
            <AnswerForm development={development} onHint={onHint} />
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
          {development.mine && <StoppedActions development={development} onHint={onHint} />}
        </>
      )
    case 'finished':
      return development.summary ? (
        <Summary text={development.summary} events={activity} />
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

/** The human's answer: each question with its answer when it was given with options, else its text. */
function Answer({ text }: { text: string }) {
  const pairs = askedPairs(text)
  if (!pairs) {
    return <YourAnswer text={text} />
  }
  return (
    <YourAnswer>
      <dl className="asked">
        {pairs.map((pair, index) => (
          <div key={index}>
            <dt>{pair.question}</dt>
            <dd className="message__answer">{pair.answer}</dd>
          </div>
        ))}
      </dl>
    </YourAnswer>
  )
}

function DeveloperMessage({ label, text, events }: { label: string; text: string; events: AgentEvent[] }) {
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
        {open && <ActivityList events={events} bounded />}
        <div className="message__body">
          <Markdown>{text}</Markdown>
        </div>
      </div>
    </article>
  )
}

function Summary({ text, events }: { text: string; events: AgentEvent[] }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="summary">
      <div className="summary__head">
        <h3 className="summary__title">Resumen</h3>
        {events.length > 0 && <ActivityToggle count={events.length} open={open} onToggle={() => setOpen(!open)} />}
      </div>
      {open && <ActivityList events={events} bounded />}
      <div className="message__body">
        <Markdown>{text}</Markdown>
      </div>
    </div>
  )
}

function AnswerForm({ development, onHint }: { development: Development; onHint: Hint }) {
  const send = useAnswer(development.task_key)
  const abandon = useAbandon(development.task_key)
  const approving = send.isPending && send.variables === APPROVAL
  const review = asksApproval(development.question)
  return (
    <ReplyForm
      placeholder={review ? 'Describe los cambios que quieres' : 'Escribe tu respuesta al Developer'}
      submitLabel={review ? 'Pedir cambios' : 'Responder'}
      sending={send.isPending && !approving}
      abandoning={abandon.isPending}
      error={send.error ?? abandon.error}
      abandonQuestion={abandonQuestion(development.task_key)}
      onSend={(text) => send.mutate(text)}
      onAbandon={() => abandon.mutate()}
      onHint={(action) => onHint(action === 'approve' || action === 'reject' ? 'answer' : action)}
      approve={review ? { label: 'Aprobar', approving, onApprove: () => send.mutate(APPROVAL) } : undefined}
    />
  )
}

function StoppedActions({ development, onHint }: { development: Development; onHint: Hint }) {
  const retry = useRetry(development.task_key)
  const abandon = useAbandon(development.task_key)
  return (
    <RetryActions
      retrying={retry.isPending}
      abandoning={abandon.isPending}
      error={retry.error ?? abandon.error}
      abandonQuestion={abandonQuestion(development.task_key)}
      onRetry={() => retry.mutate()}
      onAbandon={() => abandon.mutate()}
      onHint={onHint}
    />
  )
}

function abandonQuestion(taskKey: string) {
  return `¿Abandonar el desarrollo de ${taskKey}? Se cierra sin terminar; después puedes iniciar otro.`
}

function Details({ development }: { development: Development }) {
  return (
    <aside className="card details" aria-labelledby="details-title">
      <h2 className="card__title" id="details-title">
        Detalles
      </h2>
      <StageRail development={development} />
      <dl>
        <dt>Estado</dt>
        <dd>{statusLabel(development)}</dd>
        {development.status === 'finished' && (
          <>
            <dt>Resultado</dt>
            <dd>{outcomeLabel(development.outcome)}</dd>
          </>
        )}
        {development.pull_request && (
          <>
            <dt>Pull request</dt>
            <dd className="details__address">
              <a href={development.pull_request} target="_blank" rel="noreferrer">
                {pullRequestLabel(development.pull_request)}
                <span className="visually-hidden"> (se abre en otra pestaña)</span>
              </a>
            </dd>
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

function DetailSkeleton() {
  return (
    <div className="detail-skeleton" aria-busy="true" aria-label="Cargando el desarrollo">
      <span className="skeleton" style={{ width: '12rem', height: '2.25rem' }} />
      <div className="card skeleton-card" style={{ height: '17rem' }} />
      <div className="card skeleton-card" style={{ height: '12rem' }} />
    </div>
  )
}
