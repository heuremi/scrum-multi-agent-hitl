import SystemNote from '../../ui/SystemNote'
import type { TopicState } from '../model/agenda'
import { developerAsksText, type Position } from '../model/question'
import { TOPICS, type Topic } from '../model/topics'
import { PointChips } from '../proposal/Chips'
import CurrentProposal from '../proposal/CurrentProposal'
import SprintLines from '../proposal/SprintLines'
import Verbatim from '../../ui/Verbatim'
import { POLL_MS } from '../queries'
import { Decision, Stopped } from './Decision'
import Feedback from './Feedback'
import type { Live, OnHint } from './live'

/** What a station shows under its title: what comes, what was approved, or the current step. */
export default function StopBody({ topic, state, live, onHint }: { topic: Topic; state: TopicState; live: Live; onHint: OnHint }) {
  const { sprint, agenda } = live
  const ahead = TOPICS.find((item) => item.topic === topic)?.ahead ?? ''

  if (state === 'ahead') {
    return <p className="stop__ahead">{ahead}</p>
  }
  if (state === 'done') {
    switch (topic) {
      case 'why':
        return agenda.goal ? <p className="stop__summary">{agenda.goal}</p> : <Unseen />
      case 'what':
        return agenda.estimate ? <PointChips stories={agenda.estimate.inSprint} /> : <Unseen />
      case 'how':
        return null
      case 'close':
        return <SprintLines sprint={sprint} titles={agenda.estimate?.inSprint ?? []} />
    }
  }
  return <Current topic={topic} live={live} onHint={onHint} />
}

function Unseen() {
  return <p className="stop__ahead">Aprobado. Este navegador no vio la propuesta.</p>
}

function Current({ topic, live, onHint }: { topic: Topic; live: Live; onHint: OnHint }) {
  const { planning } = live.sprint
  const position = live.agenda.position
  const actor = position && ['goal', 'candidates'].includes(position.step) ? 'El Product Owner' : 'El Developer'

  switch (planning.status) {
    case 'running':
      return (
        <SystemNote live>
          {runningText(actor, position, topic)} Esta página se actualiza cada {POLL_MS / 1000} s.
        </SystemNote>
      )
    case 'waiting':
      return (
        <>
          {planning.questions.length > 0 ? (
            <DeveloperAsks question={planning.question ?? ''} />
          ) : (
            <>
              <Feedback live={live} />
              <CurrentProposal question={planning.question ?? ''} />
            </>
          )}
          <Decision live={live} onHint={onHint} />
        </>
      )
    case 'stopped':
      return <Stopped live={live} />
    case 'finished':
      return (
        <>
          <SystemNote>Se alcanzó el límite de rondas de revisión sin aprobar la propuesta.</SystemNote>
          {planning.summary && <Verbatim text={planning.summary} open />}
        </>
      )
    case 'abandoned':
      return <SystemNote>Se abandonó el planning en este paso.</SystemNote>
  }
}

/** Why the Developer waits for answers, in Spanish; a pause this screen does not know shows as written. */
function DeveloperAsks({ question }: { question: string }) {
  const text = developerAsksText(question)
  return text ? <p className="stop__summary">{text}</p> : <Verbatim text={question} open />
}

function runningText(actor: string, position: Position | null, topic: Topic): string {
  if (topic === 'close') {
    return 'El Developer está publicando el sprint en Jira.'
  }
  if (!position) {
    return 'Los agentes están trabajando.'
  }
  const doing: Record<Position['step'], string> = {
    goal: 'está proponiendo el objetivo.',
    candidates: 'está proponiendo las historias.',
    estimate: 'está estimando las historias.',
    tasks: 'está dividiendo la historia en subtareas.',
    publish: 'está publicando el sprint en Jira.',
  }
  return `${actor} ${doing[position.step]}`
}
