import type { components } from '../api/schema'
import type { Tone } from '../ui/StatusBadge'

export type Development = components['schemas']['DevelopmentResponse']
export type Task = components['schemas']['TaskResponse']
export type Action = 'answer' | 'retry' | 'abandon'
export type { Tone }

const OUTCOMES: Record<string, string> = {
  completed: 'Completado',
  plan_limit_reached: 'Plan no aprobado',
  code_limit_reached: 'Código no aprobado',
  repo_not_ready: 'Repositorio no preparado',
}

export function statusLabel(development: Development): string {
  switch (development.status) {
    case 'running':
      return 'Developer trabajando'
    case 'waiting':
      return development.mine ? 'Espera tu respuesta' : 'Espera respuesta'
    case 'stopped':
      return 'Detenido'
    case 'finished':
      return 'Terminado'
    case 'abandoned':
      return 'Abandonado'
  }
}

export function outcomeLabel(outcome: string | null): string | null {
  return outcome ? (OUTCOMES[outcome] ?? outcome) : null
}

export function toneOf(development: Development): Tone {
  if (development.status === 'finished') {
    return development.outcome === 'completed' ? 'completed' : 'failed'
  }
  return development.status
}

export function isRunning(development: Development): boolean {
  return development.status === 'running'
}

export function isOpen(development: Development): boolean {
  return ['running', 'waiting', 'stopped'].includes(development.status)
}

export function actionsOf(development: Development): Action[] {
  if (!development.mine) {
    return []
  }
  if (development.status === 'waiting') {
    return ['answer', 'abandon']
  }
  if (development.status === 'stopped') {
    return ['retry', 'abandon']
  }
  return []
}

export function badgeOf(development: Development) {
  return {
    tone: toneOf(development),
    label: statusLabel(development),
    note: development.status === 'finished' ? outcomeLabel(development.outcome) : null,
  }
}
