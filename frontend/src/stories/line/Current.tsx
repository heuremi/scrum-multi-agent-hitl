import SystemNote from '../../ui/SystemNote'
import Verbatim from '../../ui/Verbatim'
import type { Station } from '../model/line'
import type { Progress } from '../model/progress'
import { promptOf } from '../model/question'
import { POLL_MS } from '../queries'
import { Stopped, TextDecision } from './Decision'
import type { Live, OnHint } from './live'
import Questions from './Questions'
import { GoalReview, StoryReview } from './Review'

/** The station where the run is: what the PO does now, what it asks, or what is left to do. */
export default function Current({ station, live, onHint }: { station: Station; live: Live; onHint: OnHint }) {
  const { run } = live
  switch (run.status) {
    case 'running':
      return (
        <SystemNote live>
          {doing(station, live)} Esta página se actualiza cada {POLL_MS / 1000} s.
        </SystemNote>
      )
    case 'waiting':
      return <Waiting live={live} onHint={onHint} />
    case 'stopped':
      return <Stopped live={live} />
    case 'abandoned':
      return <SystemNote>Se abandonó la generación en este paso.</SystemNote>
    case 'finished':
      return null
  }
}

function Waiting({ live, onHint }: { live: Live; onHint: OnHint }) {
  const { run } = live
  if (run.questions.length) {
    return <Questions key={`${run.id}:${JSON.stringify(run.questions)}`} live={live} />
  }
  const prompt = promptOf(run.question)
  if (prompt?.kind === 'goal') {
    return <GoalReview prompt={prompt} live={live} onHint={onHint} />
  }
  if (prompt?.kind === 'review') {
    return <StoryReview prompt={prompt} live={live} onHint={onHint} />
  }
  return (
    <>
      <Verbatim text={run.question ?? ''} open />
      <TextDecision live={live} onHint={onHint} />
    </>
  )
}

/** What the PO is doing, as far as this browser can tell. */
function doing(station: Station, live: Live): string {
  const { progress } = live
  if (progress.phase === null) {
    return 'El PO está trabajando.'
  }
  switch (station.kind) {
    case 'context':
      return progress.context.length
        ? 'El PO está trabajando con el contexto y tus respuestas.'
        : 'El PO está leyendo el contexto.'
    case 'goal':
      return progress.goalChanges
        ? 'El PO está proponiendo de nuevo el Product Goal con tus cambios.'
        : 'El PO está proponiendo el Product Goal.'
    case 'writing':
      return 'El PO está escribiendo las historias.'
    case 'story':
      return `El PO está refinando ${station.story.id} con tus cambios.`
    case 'pending':
      return 'El PO prepara la siguiente historia.'
    case 'close':
      return 'El PO está publicando en Jira las historias aprobadas.'
    case 'run':
      return live.run.flow === 'add' ? addingNow(progress) : 'El PO está trabajando.'
    default:
      return 'El PO está trabajando.'
  }
}

/** What the PO does with the story asked outside the kickoff: write it, refine it with changes, or finish it. */
function addingNow(progress: Progress): string {
  if (progress.current) {
    return `El PO está refinando ${progress.current} con tus cambios.`
  }
  return progress.stories.length ? 'El PO está terminando la historia nueva.' : 'El PO está escribiendo la historia que pediste.'
}
