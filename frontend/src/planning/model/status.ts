import type { Tone } from '../../ui/StatusBadge'
import type { Planning } from './planning'

const OUTCOMES: Record<string, string> = {
  completed: 'Sprint publicado',
  planning_limit_reached: 'Propuesta no aprobada',
}

export function statusLabel(planning: Planning): string {
  switch (planning.status) {
    case 'running':
      return 'Agentes trabajando'
    case 'waiting':
      return planning.mine ? 'Espera tu respuesta' : 'Espera respuesta'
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

export function toneOf(planning: Planning): Tone {
  if (planning.status === 'finished') {
    return planning.outcome === 'completed' ? 'completed' : 'failed'
  }
  return planning.status
}

export function badgeOf(planning: Planning) {
  return {
    tone: toneOf(planning),
    label: statusLabel(planning),
    note: planning.status === 'finished' ? outcomeLabel(planning.outcome) : null,
  }
}
