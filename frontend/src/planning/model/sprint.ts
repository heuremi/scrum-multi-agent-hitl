import type { Sprint } from './planning'

export type SprintStory = { key: string; tasks: string[] }

export function storiesOf(sprint: Sprint): SprintStory[] {
  return Object.entries(sprint.sprint_backlog).map(([key, tasks]) => ({ key, tasks }))
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat('es-CL', { maximumFractionDigits: 1 }).format(value)
}
