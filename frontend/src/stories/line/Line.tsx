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
  const { run } = live
  const asked = `${run.id}:${run.question}:${run.questions.length}`
  // A button that leaves with its question never reports a blur or a pointer leave, so a hint only counts for the question it was given on.
  const [hint, setHint] = useState<{ action: ReplyAction; asked: string } | null>(null)
  const [opened, setOpened] = useState<ReadonlySet<string>>(() => new Set())
  const stations = lineOf(live.backlog, live.progress)
  const current = stations.find((station) => station.state === 'current')
  const waits = run.status === 'waiting' && run.mine && current !== undefined
  const previewing = hint?.asked === asked && hint.action === 'approve'
  useBringIntoView(waits ? `station-${keyOf(current)}` : null, asked)

  function point(action: ReplyAction | null) {
    setHint(action ? { action, asked } : null)
  }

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
    <ol className={`agenda ${previewing ? 'agenda--preview' : ''}`} aria-label="Recorrido del backlog">
      {stations.map((station) => {
        const key = keyOf(station)
        const open = opened.has(key)
        const titleId = `station-${key}`
        return (
          <Stop
            key={key}
            id={titleId}
            label={topicOf(station)}
            title={<StationTitle station={station} />}
            state={station.state}
            tone={toneOf(station, live)}
            leadsOn={approvable(station, live)}
            yours={station.state === 'current' && run.status === 'waiting' && run.mine}
            aside={<StationAside station={station} live={live} titleId={titleId} open={open} onToggle={() => toggle(key)} />}
          >
            <StationBody station={station} live={live} open={open} onHint={point} />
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
