import type { ReplyAction } from '../../ui/ReplyForm'
import { storyChips, type TopicState } from '../model/agenda'
import type { Planning } from '../model/planning'
import { formatNumber } from '../model/sprint'
import type { Topic } from '../model/topics'
import { StoryChips } from '../proposal/Chips'
import type { Live } from './live'

type Props = { topic: Topic; state: TopicState; live: Live; hint: ReplyAction | null }

/** The right side of a station's title: its state, or the stories' chips while they are broken down. */
export default function StopAside({ topic, state, live, hint }: Props) {
  const { agenda } = live
  if (topic === 'how' && state !== 'ahead') {
    const chips = storyChips(agenda)
    if (chips.length) {
      const preview = hint === 'approve' && agenda.position?.step === 'tasks' ? agenda.position.story?.position : undefined
      return (
        <>
          {state === 'done' && <span className="stop__state stop__state--done">Aprobado</span>}
          <StoryChips chips={chips} preview={preview} />
        </>
      )
    }
  }
  if (state === 'current') {
    return <StateText state="current" planning={live.sprint.planning} />
  }
  if (topic === 'what' && state === 'done' && agenda.estimate) {
    return (
      <span className="stop__state stop__state--done">
        Aprobado · {formatNumber(agenda.estimate.points)} de {formatNumber(agenda.estimate.capacity)} puntos
      </span>
    )
  }
  if (topic === 'close' && state === 'done') {
    return <span className="stop__state stop__state--done">Publicado</span>
  }
  return <StateText state={state} />
}

/** The state of a station in words: approved, pending, or how the current step is. */
export function StateText({ state, planning }: { state: TopicState; planning?: Planning }) {
  if (state === 'done') {
    return <span className="stop__state stop__state--done">Aprobado</span>
  }
  if (state === 'ahead' || !planning) {
    return <span className="stop__state">Pendiente</span>
  }
  const text = {
    running: 'Trabajando',
    waiting: planning.mine ? 'Espera tu respuesta' : 'Espera respuesta',
    stopped: 'Detenido',
    finished: 'No aprobado',
    abandoned: 'Abandonado aquí',
  }[planning.status]
  return <span className={`stop__state stop__state--${planning.status}`}>{text}</span>
}
