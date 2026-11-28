import { isPublished, type Planning } from './planning'
import { APPROVAL, positionOf, proposalOf, type Position, type Proposal, type StoryLine } from './question'
import { TOPICS, topicOf, type Topic } from './topics'

/** A question the planning asked and what the human answered, or a step that was cut and retried. */
export type Turn = { question: string; answer?: string; stopped?: boolean }

export type TopicState = 'done' | 'current' | 'ahead'
export type ChipState = 'done' | 'current' | 'ahead'

/** What the agenda shows: the latest proposal of each kind this browser saw, and where the planning is. */
export type Agenda = {
  position: Position | null
  finished: boolean
  goal: string | null
  candidates: StoryLine[] | null
  estimate: Extract<Proposal, { kind: 'estimate' }> | null
  stateOf: (topic: Topic) => TopicState
}

// Where the planning is, from the current question or, while the agents work, from the last
// question this browser saw and whether it was approved.
export function positionNow(planning: Planning, turns: Turn[], partial: boolean): Position | null {
  if (planning.status === 'waiting') {
    return positionOf(planning.question)
  }
  const last = [...turns].reverse().find((turn) => turn.question)
  if (!last) {
    return partial ? null : { step: 'goal' }
  }
  const seen = positionOf(last.question)
  if (!seen) {
    return null
  }
  return last.answer === APPROVAL && planning.status !== 'abandoned' ? nextPosition(seen) : seen
}

export function nextPosition({ step, story }: Position): Position {
  switch (step) {
    case 'goal':
      return { step: 'candidates' }
    case 'candidates':
      return { step: 'estimate' }
    case 'estimate':
      return { step: 'tasks' }
    case 'tasks':
      return story && story.position < story.total
        ? { step: 'tasks', story: { key: '', position: story.position + 1, total: story.total } }
        : { step: 'publish' }
    case 'publish':
      return { step }
  }
}

export function agendaOf(planning: Planning, turns: Turn[], partial: boolean): Agenda {
  const questions = [...turns.map((turn) => turn.question), planning.status === 'waiting' ? planning.question : null]
  const proposals = questions.flatMap((question) => {
    const proposal = proposalOf(question)
    return proposal ? [proposal] : []
  })
  const latest = <K extends Proposal['kind']>(kind: K) =>
    [...proposals].reverse().find((proposal): proposal is Extract<Proposal, { kind: K }> => proposal.kind === kind) ??
    null
  const goal = latest('goal')?.goal ?? latest('candidates')?.goal ?? null
  const published = isPublished(planning)
  const position = published ? { step: 'publish' as const } : positionNow(planning, turns, partial)
  const order = TOPICS.map((item) => item.topic)
  const at = position ? order.indexOf(topicOf(position.step)) : -1

  return {
    position,
    finished: published,
    goal,
    candidates: latest('candidates')?.stories ?? null,
    estimate: latest('estimate'),
    stateOf(topic) {
      const index = order.indexOf(topic)
      if (published || index < at) {
        return 'done'
      }
      return index === at ? 'current' : 'ahead'
    },
  }
}

/** The sprint's stories while the Developer breaks them down, with where each one is. */
export function storyChips(agenda: Agenda): { key: string; points: number | null; state: ChipState }[] {
  const stories = agenda.estimate?.inSprint ?? []
  const story = agenda.position?.step === 'tasks' ? agenda.position.story : undefined
  const done = agenda.finished || agenda.position?.step === 'publish'
  if (!stories.length) {
    return story?.key ? [{ key: story.key, points: null, state: 'current' }] : []
  }
  return stories.map((item, index) => ({
    key: item.key,
    points: item.points,
    state: done ? 'done' : !story ? 'ahead' : index + 1 < story.position ? 'done' : index + 1 === story.position ? 'current' : 'ahead',
  }))
}
