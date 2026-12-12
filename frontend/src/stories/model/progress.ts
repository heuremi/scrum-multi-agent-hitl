import type { Turn } from '../history'
import { answerText } from '../../ui/answers'
import type { StoryRun } from './backlog'
import { APPROVE, REJECT, promptOf } from './question'

/** The parts of a generation, in order: the PO reads the context, proposes the Product Goal, writes the stories, publishes them. */
export type Phase = 'context' | 'goal' | 'stories' | 'publish'

/**
 * Where a story is in this run: approved, rejected, back with the PO after a change request,
 * left for the human to validate (the run moved on without approving it), or in review now.
 */
export type StoryState = 'approved' | 'rejected' | 'changes' | 'validate' | 'current'

/** position is the story's place in the run's review, from 1. */
export type SeenStory = { id: string; title: string; state: StoryState; changes: number; position: number }

/** A question the PO asked with options and what the human answered, in one line. */
export type AskedLine = { header: string; question: string; answer: string }

export type Progress = {
  /** null when this browser did not see enough of the run to tell. */
  phase: Phase | null
  goal: string | null
  goalApproved: boolean
  goalChanges: number
  context: AskedLine[]
  stories: SeenStory[]
  total: number | null
  /** The story in review, or the one the PO is refining. */
  current: string | null
}

// Where the run is, from the questions this browser saw, their answers, and the question waiting now.
export function progressOf(run: StoryRun, turns: Turn[], partial: boolean): Progress {
  const waiting: Turn[] = run.status === 'waiting' ? [{ question: run.question ?? '', questions: run.questions }] : []
  const start: Progress = {
    phase: partial ? null : 'context',
    goal: null,
    goalApproved: false,
    goalChanges: 0,
    context: [],
    stories: [],
    total: null,
    current: null,
  }
  const progress = [...turns.filter((turn) => !turn.stopped), ...waiting].reduce(next, start)
  // Only the generation asks about the context; another run's questions belong to its story.
  return run.flow === 'generate' ? progress : { ...progress, context: [] }
}

function next(progress: Progress, turn: Turn): Progress {
  if (turn.questions?.length) {
    const phase = progress.goal === null ? 'context' : 'stories'
    const asked = (turn.answers ?? []).map((answer, index) => ({
      header: turn.questions?.[index]?.header ?? '',
      question: turn.questions?.[index]?.question ?? '',
      answer: answerText(answer),
    }))
    return { ...progress, phase, context: phase === 'context' ? [...progress.context, ...asked] : progress.context }
  }
  const prompt = promptOf(turn.question)
  if (prompt?.kind === 'goal') {
    const reply = turn.answer?.trim()
    if (reply === undefined) {
      return { ...progress, phase: 'goal', goal: prompt.goal }
    }
    if (isWord(reply, APPROVE) || prompt.last) {
      const goal = isWord(reply, APPROVE) || !reply ? prompt.goal : reply
      return { ...progress, phase: 'stories', goal, goalApproved: true }
    }
    return { ...progress, phase: 'goal', goal: prompt.goal, goalChanges: progress.goalChanges + 1 }
  }
  if (prompt?.kind !== 'review') {
    return progress
  }
  const { story, position, total } = prompt
  const moved = progress.stories.map((seen) =>
    seen.id !== story.id && seen.state === 'changes' ? { ...seen, state: 'validate' as const } : seen,
  )
  const before = moved.find((seen) => seen.id === story.id)
  const changes = before?.changes ?? 0
  const reply = turn.answer?.trim()
  const state: StoryState =
    reply === undefined ? 'current' : isWord(reply, APPROVE) ? 'approved' : isWord(reply, REJECT) ? 'rejected' : 'changes'
  const seen = { id: story.id, title: story.iWant, state, changes: state === 'changes' ? changes + 1 : changes, position }
  const stories = before ? moved.map((item) => (item.id === story.id ? seen : item)) : [...moved, seen]
  const decided = state === 'approved' || state === 'rejected'
  return {
    ...progress,
    phase: decided && position === total ? 'publish' : 'stories',
    stories,
    total,
    current: decided ? null : story.id,
  }
}

function isWord(reply: string, word: string): boolean {
  return reply.toLowerCase() === word
}
