import type { PointedStory, TaskLine } from './question'

// The lists inside a question: stories with their points and tasks with their hours.

export function linesUntilBlank(text: string): string[] {
  const lines = text.split('\n')
  const end = lines.findIndex((line) => line.trim() === '')
  return end === -1 ? lines : lines.slice(0, end)
}

export function pointedAfter(body: string, heading: RegExp): PointedStory[] {
  const match = body.match(heading)
  if (!match || match.index === undefined) {
    return []
  }
  return linesUntilBlank(body.slice(match.index + match[0].length)).flatMap((line) => {
    const story = line.match(/^- (\S+) (.*): ([\d.]+) points(?: \((.*)\))?$/)
    return story ? [{ key: story[1], title: story[2].trim(), points: Number(story[3]), change: changeOf(story[4]) }] : []
  })
}

function changeOf(text: string | undefined): string | null {
  if (!text) {
    return null
  }
  if (text === 'estimated now') {
    return 'estimada ahora'
  }
  const was = text.match(/^was ([\d.]+)$/)
  return was ? `antes ${was[1]}` : text
}

export function readTasks(text: string): TaskLine[] {
  const tasks: TaskLine[] = []
  for (const line of text.split('\n')) {
    const start = line.match(/^\d+\. (.*) \(([\d.]+) h\)$/)
    const current = tasks[tasks.length - 1]
    if (start) {
      tasks.push({ summary: start[1].trim(), hours: Number(start[2]), description: '', criteria: [] })
    } else if (current && /^ {3}- /.test(line)) {
      current.criteria.push(line.replace(/^ {3}- /, '').trim())
    } else if (current && line.trim()) {
      current.description = [current.description, line.trim()].filter(Boolean).join('\n')
    }
  }
  return tasks
}
