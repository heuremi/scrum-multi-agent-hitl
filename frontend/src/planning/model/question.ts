import { pointedAfter, readTasks, linesUntilBlank } from './lines'

// The API sends the step and the proposal only inside the question text, so they are read from it
// here; when the API sends them as data, this file changes and the screen stays the same.
export type Step = 'goal' | 'candidates' | 'estimate' | 'tasks' | 'publish'
export type StoryRef = { key: string; position: number; total: number }
export type Position = { step: Step; story?: StoryRef }

export type StoryLine = { key: string; title: string }
export type PointedStory = StoryLine & { points: number; change: string | null }
export type TaskLine = { summary: string; hours: number; description: string; criteria: string[] }

export type Proposal =
  | { kind: 'goal'; goal: string }
  | { kind: 'candidates'; goal: string | null; stories: StoryLine[] }
  | { kind: 'estimate'; inSprint: PointedStory[]; inBacklog: PointedStory[]; points: number; capacity: number; notes: string }
  | {
      kind: 'tasks'
      story: StoryLine & { points: number } & StoryRef
      tasks: TaskLine[]
      total: number
      notes: string
    }

/** What the agents accept as approval: any other answer is feedback. */
export const APPROVAL = 'yes'

const REVIEW = /\n*Reply "yes" to approve, or describe the changes you want\.\s*$/
const NOTES = '\n\nNotes from the Developer:\n'

// The pauses while the Developer waits for the answers to its questions with options.
const ASKS_ESTIMATE = /^The Developer needs your answers to estimate the candidate stories\.$/
const ASKS_TASKS = /^The Developer needs your answers to break (\S+) .* \(story (\d+) of (\d+)\) into tasks\.$/

const OPENINGS: [RegExp, Step][] = [
  [/^The Product Owner proposes this sprint goal:/, 'goal'],
  [/The Product Owner proposes these stories/, 'candidates'],
  [/^The Developer gave story points/, 'estimate'],
  [/^The Developer broke \S+ .* into tasks:/m, 'tasks'],
  [ASKS_ESTIMATE, 'estimate'],
  [/^The Developer needs your answers to break /, 'tasks'],
]

const TASKS_HEADER = /^The Developer broke (\S+) (.*) \(([\d.]+) points, story (\d+) of (\d+)\) into tasks:$/m

export function positionOf(question: string | null | undefined): Position | null {
  if (!question) {
    return null
  }
  const step = OPENINGS.find(([opening]) => opening.test(question))?.[1]
  if (!step) {
    return null
  }
  if (step !== 'tasks') {
    return { step }
  }
  const header = question.match(TASKS_HEADER)
  if (header) {
    return { step, story: { key: header[1], position: Number(header[4]), total: Number(header[5]) } }
  }
  const asks = question.match(ASKS_TASKS)
  return asks ? { step, story: { key: asks[1], position: Number(asks[2]), total: Number(asks[3]) } } : { step }
}

/** The pause while the Developer waits for the answers to its questions, in Spanish; null for any other question. */
export function developerAsksText(question: string | null | undefined): string | null {
  if (!question) {
    return null
  }
  if (ASKS_ESTIMATE.test(question)) {
    return 'El Developer necesita tus respuestas para estimar las historias candidatas.'
  }
  const asks = question.match(ASKS_TASKS)
  return asks ? `El Developer necesita tus respuestas para dividir ${asks[1]} en subtareas.` : null
}

/** The proposal inside a question, or null when its text is not the one this screen knows. */
export function proposalOf(question: string | null | undefined): Proposal | null {
  const position = positionOf(question)
  if (!question || !position) {
    return null
  }
  const [body, notes = ''] = question.replace(REVIEW, '').split(NOTES)
  switch (position.step) {
    case 'goal': {
      const goal = body.replace(/^The Product Owner proposes this sprint goal:\n/, '').trim()
      return goal ? { kind: 'goal', goal } : null
    }
    case 'candidates': {
      const goal = body.match(/^Sprint goal: (.*)$/m)?.[1]?.trim() ?? null
      const list = body.split(/proposes these stories to reach it:\n/)[1] ?? ''
      const stories = linesUntilBlank(list).flatMap((line) => {
        const match = line.match(/^- (\S+) (.*)$/)
        return match ? [{ key: match[1], title: match[2].trim() }] : []
      })
      return stories.length ? { kind: 'candidates', goal, stories } : null
    }
    case 'estimate': {
      const total = body.match(/^In the sprint \(([\d.]+) of ([\d.]+) points\):$/m)
      if (!total) {
        return null
      }
      return {
        kind: 'estimate',
        inSprint: pointedAfter(body, /^In the sprint \(.*\):\n/m),
        inBacklog: pointedAfter(body, /^Stay in the backlog:\n/m),
        points: Number(total[1]),
        capacity: Number(total[2]),
        notes: notes.trim(),
      }
    }
    case 'tasks': {
      const header = body.match(TASKS_HEADER)
      const total = body.match(/^Total: ([\d.]+) hours\.$/m)
      if (!header || !total) {
        return null
      }
      const tasks = readTasks(body.slice(body.indexOf(header[0]) + header[0].length, body.indexOf(total[0])))
      if (!tasks.length) {
        return null
      }
      return {
        kind: 'tasks',
        story: {
          key: header[1],
          title: header[2].trim(),
          points: Number(header[3]),
          position: Number(header[4]),
          total: Number(header[5]),
        },
        tasks,
        total: Number(total[1]),
        notes: notes.trim(),
      }
    }
    case 'publish':
      return null
  }
}
