import { useState, type ReactNode } from 'react'
import type { ReplyAction } from '../../ui/ReplyForm'
import { nextPosition, type TopicState } from '../model/agenda'
import type { Planning } from '../model/planning'
import type { Position } from '../model/question'
import { TOPICS, topicOf, type Topic } from '../model/topics'
import Verbatim from '../proposal/Verbatim'
import { Decision } from './Decision'
import type { Live } from './live'
import StopAside, { StateText } from './StopAside'
import StopBody from './StopBody'
import StopTitle from './StopTitle'

/** The ceremony as a vertical line: Why, What, How and Close are its stations. Without a planning it only shows what comes. */
export default function Agenda(props: Partial<Live>) {
  const [hint, setHint] = useState<ReplyAction | null>(null)
  const live = props.sprint && props.agenda && props.history ? (props as Live) : null
  const planning = live?.sprint.planning
  const position = live?.agenda.position ?? null
  const unknown = planning?.status === 'waiting' && !position

  return (
    <>
      {live && unknown && (
        <section className="card planning-unknown" aria-labelledby="unknown-title">
          <h2 className="card__title" id="unknown-title">
            Propuesta actual
          </h2>
          <Verbatim text={live.sprint.planning.question ?? ''} open />
          <Decision live={live} onHint={setHint} />
        </section>
      )}
      <ol className={`agenda ${hint === 'approve' ? 'agenda--preview' : ''}`} aria-label="Recorrido del planning">
        {TOPICS.map((item) => {
          const state: TopicState = live ? live.agenda.stateOf(item.topic) : 'ahead'
          return (
            <Stop
              key={item.topic}
              topic={item.topic}
              label={item.label}
              title={live && state !== 'ahead' ? <StopTitle topic={item.topic} title={item.title} live={live} /> : item.title}
              state={state}
              tone={state === 'current' && planning ? dotTone(planning) : state}
              leadsOn={live ? approvalLeavesTopic(position, item.topic, state) : false}
              yours={state === 'current' && planning?.status === 'waiting' && planning.mine}
              aside={
                live ? (
                  unknown ? null : (
                    <StopAside topic={item.topic} state={state} live={live} hint={hint} />
                  )
                ) : (
                  <StateText state="ahead" />
                )
              }
            >
              {live ? (
                <StopBody topic={item.topic} state={state} live={live} onHint={setHint} />
              ) : (
                <p className="stop__ahead">{item.ahead}</p>
              )}
            </Stop>
          )
        })}
      </ol>
    </>
  )
}

type StopProps = {
  topic: Topic
  label: string
  title: ReactNode
  state: TopicState
  tone: string
  leadsOn: boolean
  yours?: boolean
  aside: ReactNode
  children: ReactNode
}

function Stop({ topic, label, title, state, tone, leadsOn, yours = false, aside, children }: StopProps) {
  return (
    <li
      className={`stop stop--${state} stop--tone-${tone} ${leadsOn ? 'stop--leads' : ''} ${yours ? 'stop--yours' : ''}`}
      aria-current={state === 'current' ? 'step' : undefined}
      aria-labelledby={`stop-${topic}`}
    >
      <span className="stop__rail" aria-hidden="true">
        <span className="stop__dot" />
      </span>
      <section className="stop__card">
        <header className="stop__head">
          <span className="stop__topic">{label}</span>
          <h2 className="stop__title" id={`stop-${topic}`}>
            {title}
          </h2>
          <div className="stop__aside">{aside}</div>
        </header>
        {children}
      </section>
    </li>
  )
}

function dotTone(planning: Planning): string {
  if (planning.status === 'finished') {
    return planning.outcome === 'completed' ? 'done' : 'stopped'
  }
  return planning.status
}

/** Whether approving the current proposal moves the planning to the next station of the line. */
function approvalLeavesTopic(position: Position | null, topic: Topic, state: TopicState): boolean {
  if (state !== 'current' || !position) {
    return false
  }
  return topicOf(nextPosition(position).step) !== topic
}
