import { describe, expect, test } from 'vitest'
import type { Turn } from '../history'
import type { Question, StoryRun } from './backlog'
import { progressOf } from './progress'
import { QUESTIONS } from './questions.fixture'

const asked: Question[] = [
  {
    header: 'Anticipación',
    question: '¿Con cuánta anticipación se reserva?',
    options: [
      { label: '24 horas', description: 'Un día antes.' },
      { label: '48 horas', description: 'Dos días antes.' },
    ],
    multi_select: false,
  },
]

function run(changes: Partial<StoryRun> = {}): StoryRun {
  return { id: 'run-1', flow: 'generate', status: 'running', question: null, questions: [], summary: null, mine: true, ...changes }
}

const contextTurn: Turn = {
  question: QUESTIONS.asks,
  questions: asked,
  answers: [{ selected: ['24 horas'], other: '', unknown: false }],
}
const goalApproved: Turn = { question: QUESTIONS.goal, answer: 'aprobar' }

describe('progressOf', () => {
  test('starts with the context, unless this browser did not see the start', () => {
    expect(progressOf(run(), [], false).phase).toBe('context')
    expect(progressOf(run(), [], true).phase).toBeNull()
  })

  test('keeps the answers about the context and waits on the Product Goal', () => {
    const progress = progressOf(run({ status: 'waiting', question: QUESTIONS.goal }), [contextTurn], false)
    expect(progress.context).toEqual([
      { header: 'Anticipación', question: '¿Con cuánta anticipación se reserva?', answer: '24 horas' },
    ])
    expect(progress.phase).toBe('goal')
    expect(progress.goalApproved).toBe(false)
  })

  test('a change request keeps the PO on the Product Goal; approving it moves to the stories', () => {
    const asked = progressOf(run(), [contextTurn, { question: QUESTIONS.goal, answer: 'Más corto' }], false)
    expect(asked).toMatchObject({ phase: 'goal', goalChanges: 1, goalApproved: false })
    expect(progressOf(run(), [contextTurn, goalApproved], false)).toMatchObject({ phase: 'stories', goalApproved: true })
  })

  test('on the last proposal, a written reply is the Product Goal', () => {
    const progress = progressOf(run(), [{ question: QUESTIONS.goalLast, answer: 'Reservar sin correos.' }], false)
    expect(progress).toMatchObject({ goal: 'Reservar sin correos.', goalApproved: true, phase: 'stories' })
  })

  test('the questions of a run that adds a story are not the context of the kickoff', () => {
    const progress = progressOf(run({ flow: 'add', status: 'waiting', question: QUESTIONS.reviewWithoutPending }), [contextTurn], false)
    expect(progress.context).toEqual([])
  })

  test('questions after the Product Goal belong to the stories, not to the context', () => {
    const progress = progressOf(run({ status: 'waiting', question: QUESTIONS.asks, questions: asked }), [goalApproved], false)
    expect(progress.phase).toBe('stories')
    expect(progress.context).toEqual([])
  })

  test('follows each story: in review, back with the PO after changes, approved', () => {
    const review = progressOf(run({ status: 'waiting', question: QUESTIONS.review }), [goalApproved], false)
    expect(review.stories).toEqual([
      { id: 'US-3', title: 'cancelar mis propias reservas', state: 'current', changes: 0, position: 3 },
    ])
    expect(review).toMatchObject({ total: 6, current: 'US-3', phase: 'stories' })

    const changed = progressOf(run(), [goalApproved, { question: QUESTIONS.review, answer: 'Agrega el plazo' }], false)
    expect(changed.stories[0]).toMatchObject({ state: 'changes', changes: 1 })
    expect(changed.current).toBe('US-3')

    const approved = progressOf(
      run(),
      [goalApproved, { question: QUESTIONS.review, answer: 'Agrega el plazo' }, { question: QUESTIONS.review, answer: 'Aprobar' }],
      false,
    )
    expect(approved.stories[0]).toMatchObject({ state: 'approved', changes: 1 })
    expect(approved.current).toBeNull()
  })

  test('a story the run left after changes waits for the human to validate it', () => {
    const progress = progressOf(
      run({ status: 'waiting', question: QUESTIONS.reviewWithoutPending }),
      [goalApproved, { question: QUESTIONS.review, answer: 'Agrega el plazo' }],
      false,
    )
    expect(progress.stories.map((story) => [story.id, story.state])).toEqual([
      ['US-3', 'validate'],
      ['US-1', 'current'],
    ])
  })

  test('deciding the last story leaves the PO publishing', () => {
    const last = { question: QUESTIONS.review.replace('Story 3 of 6', 'Story 6 of 6'), answer: 'rechazar' }
    expect(progressOf(run(), [goalApproved, last], false)).toMatchObject({ phase: 'publish', current: null })
  })
})
