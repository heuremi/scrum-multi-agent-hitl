import { useState } from 'react'
import type { ReplyAction } from '../../ui/ReplyForm'
import Stop from '../../ui/Stop'
import { nextPosition, type TopicState } from '../model/agenda'
import type { Planning } from '../model/planning'
import type { Position } from '../model/question'
import { TOPICS, topicOf, type Topic } from '../model/topics'
import Verbatim from '../../ui/Verbatim'
import { Decision } from './Decision'
import type { Live } from './live'
import StopAside, { StateText } from './StopAside'
import StopBody from './StopBody'
import StopTitle from './StopTitle'

/** The ceremony as a vertical line: Why, What, How and Close are its stations. Without a planning it only shows what comes. */
export default function Agenda(props: Partial<Live>) {
  const live = props.sprint && props.agenda && props.history ? (props as Live) : null
  const planning = live?.sprint.planning
  const position = live?.agenda.position ?? null
  const unknown = planning?.status === 'waiting' && !position
  const asked = `${planning?.id}:${planning?.question}`
  // A button that leaves with its question never reports a blur or a pointer leave, so a hint only counts for the question it was given on.
  const [given, setGiven] = useState<{ action: ReplyAction; asked: string } | null>(null)
  const hint = given?.asked === asked ? given.action : null

  function setHint(action: ReplyAction | null) {
    setGiven(action ? { action, asked } : null)
  }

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
              id={`stop-${item.topic}`}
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
