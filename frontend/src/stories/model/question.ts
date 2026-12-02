// The API sends the proposed Product Goal and the story in review only inside the question text, so
// they are read from it here; when the API sends them as data, this file changes and the screen stays the same.

export type StoryText = {
  id: string
  asA: string
  iWant: string
  soThat: string
  criteria: string[]
  source: string
  /** What the human answered "No sé": the client answers it later. */
  pending: string[]
}

export type Prompt =
  | { kind: 'goal'; goal: string; last: boolean }
  | { kind: 'review'; position: number; total: number; story: StoryText }

/** The replies the backend reads as approval and as rejection; any other reply is feedback. */
export const APPROVE = 'aprobar'
export const REJECT = 'rechazar'

const GOAL = /^The Product Owner proposes this product goal:\n([\s\S]*?)\n\n(This was the last proposal\. )?Reply "aprobar"/
const REVIEW = /^Story (\d+) of (\d+)\n\n\[([^\]\n]+)\]\n([\s\S]*?)\n\nReply "aprobar" to approve it, "rechazar" to reject it, or write your feedback to refine it\.\s*$/
const STORY =
  /^As a: (.*)\nI want: (.*)\nSo that: (.*)\n\nAcceptance criteria:\n([\s\S]*?)\n\nSource: ([\s\S]*?)(?:\n\nPending, to resolve with the client:\n([\s\S]*))?$/

/** What the question asks the human to review, or null when its text is not one this screen knows. */
export function promptOf(question: string | null | undefined): Prompt | null {
  if (!question) {
    return null
  }
  const goal = question.match(GOAL)
  if (goal) {
    return { kind: 'goal', goal: goal[1].trim(), last: Boolean(goal[2]) }
  }
  const review = question.match(REVIEW)
  if (!review) {
    return null
  }
  const story = storyOf(review[3], review[4])
  return story ? { kind: 'review', position: Number(review[1]), total: Number(review[2]), story } : null
}

function storyOf(id: string, text: string): StoryText | null {
  const parts = text.match(STORY)
  if (!parts) {
    return null
  }
  return {
    id,
    asA: parts[1].trim(),
    iWant: parts[2].trim(),
    soThat: parts[3].trim(),
    criteria: numbered(parts[4]),
    source: parts[5].trim(),
    pending: numbered(parts[6] ?? ''),
  }
}

/** The items of a "1. …" list; a line that does not start a new item continues the previous one. */
function numbered(text: string): string[] {
  const items: string[] = []
  for (const line of text.split('\n')) {
    const item = line.match(/^\d+\. (.*)$/)
    if (item) {
      items.push(item[1])
    } else if (line.trim() && items.length) {
      items[items.length - 1] += `\n${line}`
    }
  }
  return items
}
