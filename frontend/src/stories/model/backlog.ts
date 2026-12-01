import type { components } from '../../api/schema'
import type { StoryText } from './question'

// What the API sends about the backlog. The screen reads it only through the files in this folder,
// so when the API sends more (the step, the story in review as data), only they change.
export type Backlog = components['schemas']['BacklogResponse']
export type Story = components['schemas']['StoryResponse']
export type StoryRun = components['schemas']['StoryRunResponse']
export type Question = components['schemas']['Question']
export type Answer = components['schemas']['Answer']

export function isOpen(run: StoryRun): boolean {
  return ['running', 'waiting', 'stopped'].includes(run.status)
}

export function isRunning(run: StoryRun | null | undefined): boolean {
  return run?.status === 'running'
}

/** A saved story in the shape the screen draws a story in review. */
export function textOf(story: Story): StoryText {
  return {
    id: story.id,
    asA: story.as_a,
    iWant: story.i_want,
    soThat: story.so_that,
    criteria: story.acceptance_criteria,
    source: story.source,
    pending: story.open_questions,
  }
}

/** True while the Product Owner waits for answers to questions with options, not for a text. */
export function asksWithOptions(run: StoryRun): boolean {
  return run.status === 'waiting' && run.questions.length > 0
}
