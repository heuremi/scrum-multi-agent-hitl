import Verbatim from '../../ui/Verbatim'
import { textOf } from '../model/backlog'
import { wordsOf } from '../model/flow'
import type { Station } from '../model/line'
import Current from './Current'
import type { Live, OnHint } from './live'
import { goalOf, moreId } from './more'
import { keyOf } from './names'
import StoryBody from './StoryBody'
import '../../ui/questions.css'

const AHEAD: Record<Station['kind'], string> = {
  context: 'El PO lee el contexto y te pregunta lo que falta.',
  goal: 'El PO propone el Product Goal; tú lo apruebas o pides cambios.',
  writing: 'El PO escribe las historias y te muestra cada una para que la revises.',
  story: '',
  pending: 'El PO te muestra cada una para que la revises.',
  saved: '',
  run: '',
  close: '',
}

type Props = { station: Station; live: Live; open: boolean; onHint: OnHint }

/** What a station shows under its title: what comes, the current step, or, once opened, what was decided there. */
export default function StationBody({ station, live, open, onHint }: Props) {
  if (station.state === 'current') {
    return <Current station={station} live={live} onHint={onHint} />
  }
  if (station.state === 'ahead') {
    return (
      <p className="stop__ahead">{station.kind === 'close' ? wordsOf(live.run.flow).closeAhead : AHEAD[station.kind]}</p>
    )
  }
  const id = moreId(keyOf(station))
  switch (station.kind) {
    case 'goal':
      // The approved goal keeps one line; opening the station shows it whole.
      return (
        <p className={`stop__summary ${open ? '' : 'stop__summary--line'}`} id={id}>
          {goalOf(live) ?? 'Aprobado. Este navegador no vio la propuesta.'}
        </p>
      )
    case 'context':
      return (
        <div className="station-more" id={id} hidden={!open}>
          <Answers live={live} />
        </div>
      )
    case 'saved':
      return (
        <div className="station-more" id={id} hidden={!open}>
          <StoryBody story={textOf(station.story)} />
        </div>
      )
    case 'close':
      return live.run.summary ? (
        <div className="station-more" id={id} hidden={!open}>
          <Verbatim text={live.run.summary} open />
        </div>
      ) : null
    default:
      return null
  }
}

/** The instruction the generation started from, and what the human answered about the context. */
function Answers({ live }: { live: Live }) {
  return (
    <dl className="asked">
      <div>
        <dt>Instrucción</dt>
        <dd>{live.backlog.instruction}</dd>
      </div>
      {live.progress.context.map((item, index) => (
        <div key={index}>
          <dt>{item.question}</dt>
          <dd>{item.answer}</dd>
        </div>
      ))}
    </dl>
  )
}
