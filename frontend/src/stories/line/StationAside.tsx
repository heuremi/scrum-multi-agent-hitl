import type { ReactNode } from 'react'
import Icon from '../../ui/Icon'
import type { Story } from '../model/backlog'
import type { Station } from '../model/line'
import type { SeenStory } from '../model/progress'
import { currentText } from '../model/status'
import type { Live } from './live'
import { hasMore, moreId } from './more'
import { keyOf } from './names'

type Props = { station: Station; live: Live; titleId: string; open: boolean; onToggle: () => void }

/** The right side of a station's title: where it is, or what was decided there; a decided station opens from it. */
export default function StationAside({ station, live, titleId, open, onToggle }: Props) {
  if (station.state === 'current') {
    return <span className={`stop__state stop__state--${live.run.status}`}>{currentAside(station, live)}</span>
  }
  if (station.state === 'ahead') {
    return <span className="stop__state">Pendiente</span>
  }
  if (!hasMore(station, live)) {
    return <Decided station={station} live={live} />
  }
  return (
    <button
      type="button"
      id={`${titleId}-state`}
      className="station-toggle"
      aria-labelledby={`${titleId} ${titleId}-state`}
      aria-expanded={open}
      aria-controls={moreId(keyOf(station))}
      onClick={onToggle}
    >
      <Decided station={station} live={live} />
      <Icon name={open ? 'chevron-down' : 'chevron-right'} />
    </button>
  )
}

/** What was decided at a station behind the run. */
function Decided({ station, live }: { station: Station; live: Live }) {
  switch (station.kind) {
    case 'context': {
      const answered = live.progress.context.length
      return <Done>{answered ? `${answered} ${answered === 1 ? 'respondida' : 'respondidas'}` : 'Listo'}</Done>
    }
    case 'goal':
      return <Done>{withChanges('Aprobado', live.progress.goalChanges)}</Done>
    case 'story':
      return <SeenState story={station.story} />
    case 'saved':
      return <SavedState story={station.story} />
    case 'close':
      return <Done>Publicado</Done>
    default:
      return <Done>Listo</Done>
  }
}

function currentAside(station: Station, live: Live): string {
  const { run, progress } = live
  if (station.kind === 'story' && run.status === 'waiting' && progress.total) {
    return `${station.story.position} de ${progress.total} · ${currentText(run)}`
  }
  if (station.kind === 'story' && run.status === 'running') {
    return 'Refinando'
  }
  return currentText(run)
}

function SeenState({ story }: { story: SeenStory }) {
  switch (story.state) {
    case 'approved':
      return <Done>{withChanges('Aprobada', story.changes)}</Done>
    case 'rejected':
      return <span className="stop__state">Rechazada</span>
    case 'validate':
      return <span className="stop__state stop__state--stopped">Por validar</span>
    default:
      return <span className="stop__state">Pediste cambios</span>
  }
}

/** A saved story's decision and, once published, its key in Jira as the station name. */
function SavedState({ story }: { story: Story }) {
  switch (story.status) {
    case 'approved':
      return (
        <Done>
          Aprobada{story.tracker_key ? ' · ' : ' · sin publicar'}
          {story.tracker_key && <span className="station-key">{story.tracker_key}</span>}
        </Done>
      )
    case 'rejected':
      return <span className="stop__state">Rechazada</span>
    case 'needs_human_validation':
      return <span className="stop__state stop__state--stopped">Por validar</span>
    default:
      return <span className="stop__state">Pendiente</span>
  }
}

function Done({ children }: { children: ReactNode }) {
  return <span className="stop__state stop__state--done">{children}</span>
}

function withChanges(text: string, changes: number): string {
  return changes ? `${text} · ${changes} ${changes === 1 ? 'cambio' : 'cambios'}` : text
}
