import { describe, expect, test } from 'vitest'
import type { Backlog, Story, StoryRun } from './backlog'
import { lineOf } from './line'
import type { Progress, SeenStory } from './progress'

function run(changes: Partial<StoryRun> = {}): StoryRun {
  return { id: 'run-1', flow: 'generate', status: 'running', question: null, questions: [], summary: null, mine: true, ...changes }
}

function backlog(changes: Partial<Backlog> = {}): Backlog {
  return {
    instruction: 'Historias',
    context: '# Visión',
    product_goal: '',
    stories: [],
    run: run(),
    kickoff_done: false,
    ...changes,
  }
}

function progress(changes: Partial<Progress> = {}): Progress {
  return { phase: 'context', goal: null, goalApproved: false, goalChanges: 0, context: [], stories: [], total: null, current: null, ...changes }
}

function seen(position: number, state: SeenStory['state'], id = `US-${position}`): SeenStory {
  return { id, title: `historia ${position}`, state, changes: 0, position }
}

function story(id: string, status: string): Story {
  return {
    id,
    as_a: 'profesor',
    i_want: 'reservar una sala',
    so_that: 'tener dónde hacer clases',
    acceptance_criteria: [],
    source: '',
    open_questions: [],
    status,
    tracker_key: status === 'approved' ? 'SCRUM-41' : '',
  }
}

const shape = (stations: ReturnType<typeof lineOf>) =>
  stations.map((station) => [station.kind === 'story' ? station.story.id : station.kind, station.state])

describe('lineOf', () => {
  test('a generation that starts shows every part ahead of the context', () => {
    expect(shape(lineOf(backlog(), progress()))).toEqual([
      ['context', 'current'],
      ['goal', 'ahead'],
      ['writing', 'ahead'],
      ['close', 'ahead'],
    ])
  })

  test('while the PO writes the stories, they are one station', () => {
    expect(shape(lineOf(backlog(), progress({ phase: 'stories' })))).toEqual([
      ['context', 'done'],
      ['goal', 'done'],
      ['writing', 'current'],
      ['close', 'ahead'],
    ])
  })

  test('each reviewed story is a station, and the rest wait together under their keys', () => {
    const stations = lineOf(
      backlog({ run: run({ status: 'waiting' }) }),
      progress({ phase: 'stories', stories: [seen(1, 'approved'), seen(2, 'approved'), seen(3, 'current')], total: 6, current: 'US-3' }),
    )
    expect(shape(stations)).toEqual([
      ['context', 'done'],
      ['goal', 'done'],
      ['US-1', 'done'],
      ['US-2', 'done'],
      ['US-3', 'current'],
      ['pending', 'ahead'],
      ['close', 'ahead'],
    ])
    expect(stations[5]).toMatchObject({ kind: 'pending', first: 4, last: 6, keys: 'US-4 a US-6' })
  })

  test('the pending stories have no keys when the run does not number them in order', () => {
    const stations = lineOf(backlog(), progress({ phase: 'stories', stories: [seen(1, 'current', 'US-7')], total: 2, current: 'US-7' }))
    expect(stations.find((station) => station.kind === 'pending')).toMatchObject({ first: 2, last: 2, keys: null })
  })

  test('between two reviews the next story is where the run is', () => {
    const stations = lineOf(backlog(), progress({ phase: 'stories', stories: [seen(1, 'approved')], total: 3 }))
    expect(shape(stations).slice(2)).toEqual([
      ['US-1', 'done'],
      ['pending', 'current'],
      ['close', 'ahead'],
    ])
  })

  test('a finished generation is the saved backlog, every station done', () => {
    const saved = backlog({ run: run({ status: 'finished' }), stories: [story('US-1', 'approved'), story('US-2', 'rejected')] })
    expect(lineOf(saved, progress({ phase: null })).map((station) => [station.kind, station.state])).toEqual([
      ['context', 'done'],
      ['goal', 'done'],
      ['saved', 'done'],
      ['saved', 'done'],
      ['close', 'done'],
    ])
  })

  test('a run of another flow shows the saved stories and the run in course before the close', () => {
    const other = backlog({ run: run({ flow: 'add', status: 'waiting' }), stories: [story('US-1', 'approved')] })
    expect(lineOf(other, progress()).map((station) => [station.kind, station.state])).toEqual([
      ['context', 'done'],
      ['goal', 'done'],
      ['saved', 'done'],
      ['run', 'current'],
      ['close', 'ahead'],
    ])
  })
})
