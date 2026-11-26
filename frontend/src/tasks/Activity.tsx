import { useEffect, useRef, useState } from 'react'
import Icon, { type IconName } from '../ui/Icon'
import Markdown from '../ui/Markdown'
import type { AgentEvent } from './events'

const ICONS: Record<AgentEvent['kind'], IconName> = { text: 'message', tool: 'tool', error: 'alert' }

export function ActivityList({
  events,
  live = false,
  bounded = false,
}: {
  events: AgentEvent[]
  live?: boolean
  bounded?: boolean
}) {
  const list = useRef<HTMLOListElement>(null)

  useEffect(() => {
    if (live && list.current) {
      list.current.scrollTop = list.current.scrollHeight
    }
  }, [live, events.length])

  return (
    <ol ref={list} className={`activity-list${bounded ? ' activity-list--bounded' : ''}`}>
      {events.map((event, index) => (
        <ActivityRow key={index} event={event} now={live && index === events.length - 1} />
      ))}
    </ol>
  )
}

export function ActivityToggle({
  count,
  open,
  live = false,
  onToggle,
}: {
  count: number
  open: boolean
  live?: boolean
  onToggle: () => void
}) {
  const label = `${count} ${count === 1 ? 'actividad' : 'actividades'}${live ? ' · en vivo' : ''}`
  return (
    <button type="button" className="activity-toggle" aria-expanded={open} onClick={onToggle}>
      {live && <span className="live__dot" aria-hidden="true" />}
      <span>{label}</span>
      <Icon name={open ? 'chevron-down' : 'chevron-right'} />
    </button>
  )
}

export function ActivityNote({ children }: { children: string }) {
  return <p className="activity-note">{children}</p>
}

export function ActivityGroup({ events, live = false, note }: { events: AgentEvent[]; live?: boolean; note?: string }) {
  const [open, setOpen] = useState(live)
  return (
    <div className="activity-group">
      <ActivityToggle count={events.length} open={open} live={live} onToggle={() => setOpen(!open)} />
      {open && note && <ActivityNote>{note}</ActivityNote>}
      {open && <ActivityList events={events} live={live} bounded />}
    </div>
  )
}

function ActivityRow({ event, now }: { event: AgentEvent; now: boolean }) {
  const [open, setOpen] = useState(false)
  const expandable = event.detail !== '' && event.detail !== event.title
  const content = (
    <>
      <Icon name={ICONS[event.kind]} />
      <span className="activity__title">
        <Title event={event} />
      </span>
      {now && <span className="activity__now">Ahora</span>}
      {expandable && <Icon name={open ? 'chevron-down' : 'chevron-right'} />}
    </>
  )

  return (
    <li className={`activity activity--${event.kind}${now ? ' is-now' : ''}`}>
      {expandable ? (
        <button type="button" className="activity__row" aria-expanded={open} onClick={() => setOpen(!open)}>
          {content}
        </button>
      ) : (
        <div className="activity__row">{content}</div>
      )}
      {open &&
        (event.kind === 'text' ? (
          <div className="activity__text">
            <Markdown>{event.detail}</Markdown>
          </div>
        ) : (
          <pre className="activity__output">{event.detail}</pre>
        ))}
    </li>
  )
}

function Title({ event }: { event: AgentEvent }) {
  const separator = event.title.indexOf(': ')
  if (event.kind !== 'tool' || separator < 0) {
    return <>{event.title}</>
  }
  return (
    <>
      <strong>{event.title.slice(0, separator)}</strong> <code>{event.title.slice(separator + 2)}</code>
    </>
  )
}
