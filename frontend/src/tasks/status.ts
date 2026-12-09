import type { components } from '../api/schema'
import type { Tone } from '../ui/StatusBadge'

export type Development = components['schemas']['DevelopmentResponse']
export type Task = components['schemas']['TaskResponse']
export type Action = 'answer' | 'retry' | 'abandon'
export type Stage = NonNullable<Development['stage']>
export type { Tone }

export const STAGES: { id: Stage; label: string }[] = [
  { id: 'prepare_repo', label: 'Preparar repositorio' },
  { id: 'plan', label: 'Plan' },
  { id: 'code', label: 'Código' },
  { id: 'pull_request_review', label: 'Revisión del PR' },
]

export function stageIndex(development: Development): number {
  return STAGES.findIndex((stage) => stage.id === development.stage)
}

export function stageLabel(development: Development): string {
  const index = stageIndex(development)
  if (index >= 0) {
    return STAGES[index].label
  }
  return isOpen(development) ? 'Todavía ninguna' : 'No registrada'
}

const OUTCOMES: Record<string, string> = {
  completed: 'Completado',
  plan_limit_reached: 'Plan no aprobado',
  code_limit_reached: 'Código no aprobado',
  commit_failed: 'Pull request no abierto',
  repo_not_ready: 'Repositorio no preparado',
  pull_request_closed: 'PR cerrado sin mergear',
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

/** What the API says while the Developer waits for the answers to its questions with options. */
export const DEVELOPER_ASKS = 'The Developer needs your answers to go on.'

/** The question as the human reads it: the pause for the Developer's questions in Spanish, any other as the API wrote it. */
export function questionText(text: string): string {
  return text === DEVELOPER_ASKS ? 'El Developer necesita tus respuestas para seguir.' : text
}

/** The reply that approves the plan, the code or the branch. */
export const APPROVAL = 'yes'

/** The plan, the code and the branch reviews end with this phrase. */
export function asksApproval(question: string | null): boolean {
  return question?.includes('Reply "yes"') ?? false
}

/** A pull request as GitHub shortens it, repository and number; any other address as it is. */
export function pullRequestLabel(address: string): string {
  const found = address.match(/github\.com\/[^/]+\/([^/]+)\/pull\/(\d+)/)
  return found ? `${found[1]} #${found[2]}` : address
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
