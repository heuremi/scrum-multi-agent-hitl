import { useState } from 'react'
import type { ReplyAction } from '../../ui/ReplyForm'
import Stop from '../../ui/Stop'
import { lineOf, type Station } from '../model/line'
import { promptOf } from '../model/question'
import { toneOf as runTone } from '../model/status'
import type { Live } from './live'
import { keyOf, topicOf } from './names'
import StationAside from './StationAside'
import StationBody from './StationBody'
import StationTitle from './StationTitle'
import { useBringIntoView } from './useBringIntoView'

/** The backlog as a line: the parts of the generation and each story are its stations, and only the current one opens. */
export default function Line({ live }: { live: Live }) {
  const [hint, setHint] = useState<ReplyAction | null>(null)
  const [opened, setOpened] = useState<ReadonlySet<string>>(() => new Set())
  const stations = lineOf(live.backlog, live.progress)
  const current = stations.find((station) => station.state === 'current')
  const { run } = live
  const waits = run.status === 'waiting' && run.mine && current !== undefined
  useBringIntoView(waits ? `station-${keyOf(current)}` : null, `${run.id}:${run.question}:${run.questions.length}`)

  function toggle(key: string) {
    setOpened((all) => {
      const next = new Set(all)
      if (!next.delete(key)) {
        next.add(key)
      }
      return next
    })
  }

  return (
    <ol className={`agenda ${hint === 'approve' ? 'agenda--preview' : ''}`} aria-label="Recorrido del backlog">
      {stations.map((station) => {
        const key = keyOf(station)
        const open = opened.has(key)
        return (
          <Stop
            key={key}
            id={`station-${key}`}
            label={topicOf(station)}
            title={<StationTitle station={station} />}
            state={station.state}
            tone={toneOf(station, live)}
            leadsOn={approvable(station, live)}
            yours={station.state === 'current' && run.status === 'waiting' && run.mine}
            aside={<StationAside station={station} live={live} open={open} onToggle={() => toggle(key)} />}
          >
            <StationBody station={station} live={live} open={open} onHint={setHint} />
          </Stop>
        )
      })}
    </ol>
  )
}

const STORY_TONE: Record<string, string> = {
  approved: 'done',
  rejected: 'abandoned',
  validate: 'stopped',
  needs_human_validation: 'stopped',
}

/** The color of a station's dot: the run's on the current one, and a story's decision on the stories behind. */
function toneOf(station: Station, live: Live): string {
  if (station.state === 'current') {
    return runTone(live.run)
  }
  if (station.kind === 'story') {
    return STORY_TONE[station.story.state] ?? station.state
  }
  if (station.kind === 'saved') {
    return STORY_TONE[station.story.status] ?? station.state
  }
  return station.state
}

/** Whether approving here leaves this station, so its rail lights up while Aprobar is pointed at. */
function approvable(station: Station, live: Live): boolean {
  const { run } = live
  if (station.state !== 'current' || run.status !== 'waiting' || !run.mine || run.questions.length) {
    return false
  }
  const prompt = promptOf(run.question)
  return (station.kind === 'goal' && prompt?.kind === 'goal') || (station.kind === 'story' && prompt?.kind === 'review')
}
