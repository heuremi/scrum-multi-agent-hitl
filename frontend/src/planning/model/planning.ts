import type { components } from '../../api/schema'

// What the API sends about a planning. The screen reads it only through the files in this folder,
// so when the API sends more (the step, the proposal as data), only they change.
export type Planning = components['schemas']['PlanningResponse']
export type Sprint = components['schemas']['SprintResponse']

export function isOpen(planning: Planning): boolean {
  return ['running', 'waiting', 'stopped'].includes(planning.status)
}

export function isRunning(planning: Planning): boolean {
  return planning.status === 'running'
}

export function isPublished(planning: Planning): boolean {
  return planning.status === 'finished' && planning.outcome === 'completed'
}
