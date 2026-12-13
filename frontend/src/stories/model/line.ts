import type { StopState } from '../../ui/Stop'
import { isOpen, type Backlog, type Story, type StoryRun } from './backlog'
import type { Phase, Progress, SeenStory } from './progress'

/** A station of the line: a part of the generation, a story of this run, or a story already in the backlog. */
export type Station =
  | { kind: 'context'; state: StopState }
  | { kind: 'goal'; state: StopState }
  | { kind: 'writing'; state: StopState }
  | { kind: 'story'; state: StopState; story: SeenStory }
  | { kind: 'pending'; state: StopState; first: number; last: number; keys: string | null }
  | { kind: 'saved'; state: StopState; story: Story }
  | { kind: 'run'; state: StopState; story: SeenStory | null }
  | { kind: 'close'; state: StopState }

export type PendingStation = Extract<Station, { kind: 'pending' }>

const ORDER: Phase[] = ['context', 'goal', 'stories', 'publish']

/** The stations of the backlog: the open or abandoned generation as this browser saw it, or the saved backlog. */
export function lineOf(backlog: Backlog, progress: Progress): Station[] {
  const run = backlog.run
  if (run && run.flow === 'generate' && run.status !== 'finished') {
    return generationLine(progress)
  }
  return savedLine(backlog, run, progress)
}

function generationLine(progress: Progress): Station[] {
  // A browser that did not see where the run is shows it at the start, with words that do not claim more.
  const at = progress.phase ? ORDER.indexOf(progress.phase) : 0
  const stateAt = (index: number): StopState => (at > index ? 'done' : at === index ? 'current' : 'ahead')
  return [
    { kind: 'context', state: stateAt(0) },
    { kind: 'goal', state: stateAt(1) },
    ...storyStations(progress, stateAt(2)),
    { kind: 'close', state: stateAt(3) },
  ]
}

function storyStations(progress: Progress, part: StopState): Station[] {
  if (part === 'ahead' || !progress.stories.length) {
    return [{ kind: 'writing', state: part }]
  }
  const reviewing = part === 'current' && progress.stories.some((story) => story.id === progress.current)
  const stations: Station[] = progress.stories.map((story) => ({
    kind: 'story',
    story,
    state: part === 'current' && story.id === progress.current ? 'current' : 'done',
  }))
  const pending = pendingOf(progress)
  if (!pending) {
    return stations
  }
  // Between two reviews the next story is on its way: it is where the run is.
  return [...stations, { ...pending, state: part === 'current' && !reviewing ? 'current' : 'ahead' }]
}

/** The stories of the run still to review, named by their keys when the run numbers them in order. */
export function pendingOf(progress: Progress): PendingStation | null {
  const seen = Math.max(0, ...progress.stories.map((story) => story.position))
  if (!progress.total || seen >= progress.total) {
    return null
  }
  const first = seen + 1
  const last = progress.total
  const numbered = progress.stories.every((story) => story.id === `US-${story.position}`)
  const keys = numbered ? (first === last ? `US-${first}` : `US-${first} a US-${last}`) : null
  return { kind: 'pending', state: 'ahead', first, last, keys }
}

function savedLine(backlog: Backlog, run: StoryRun | null, progress: Progress): Station[] {
  const open = run !== null && isOpen(run)
  // The story the PO shows for review, once this browser read it from the question.
  const story = progress.stories.find((seen) => seen.id === progress.current) ?? null
  return [
    { kind: 'context', state: 'done' },
    { kind: 'goal', state: 'done' },
    ...backlog.stories.map((story): Station => ({ kind: 'saved', state: 'done', story })),
    ...(open ? [{ kind: 'run', state: 'current', story } as const] : []),
    { kind: 'close', state: open ? 'ahead' : 'done' },
  ]
}
