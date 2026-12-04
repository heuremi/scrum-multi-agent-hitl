import type { components } from '../../api/schema'
import type { Tone } from '../../ui/StatusBadge'

export type Connection = components['schemas']['ConnectionResponse']
export type State = Connection['state']

const LABELS: Record<State, string> = {
  connected: 'Conectado',
  not_configured: 'Sin configurar',
  failed: 'Con error',
}

const TONES: Record<State, Tone> = {
  connected: 'completed',
  not_configured: 'pending',
  failed: 'failed',
}

/** The sign of a connection; while it is checked again it shows no old state. */
export function badgeOf(connection: Connection, checking = false): { tone: Tone; label: string } {
  if (checking) {
    return { tone: 'running', label: 'Probando…' }
  }
  return { tone: TONES[connection.state], label: LABELS[connection.state] }
}

/** What the menu says next to «Conexiones»: errors first, then missing settings, nothing when all works. */
export function menuNote(connections: Connection[] | undefined): { text: string; failed: boolean } | null {
  const failed = connections?.filter((connection) => connection.state === 'failed').length ?? 0
  if (failed > 0) {
    return { text: `${failed} con error`, failed: true }
  }
  const missing = connections?.filter((connection) => connection.state === 'not_configured').length ?? 0
  return missing > 0 ? { text: `${missing} sin configurar`, failed: false } : null
}

export type Guide = {
  /** Who uses the connection and for what. */
  uses: { who: string; what: string }[]
  /** The variables of .env to review when it does not work. */
  settings: string[]
  /** What happens while it has no settings. */
  without?: string
  /** What the check leaves out. */
  note?: string
}

const GUIDES: Record<string, Guide> = {
  jira: {
    uses: [
      { who: 'Product Owner', what: 'publica las historias aprobadas.' },
      { who: 'Developer', what: 'lee la tarea que desarrolla y publica el sprint.' },
      { who: 'Sprint planning', what: 'lee el backlog del proyecto.' },
    ],
    settings: ['JIRA_EMAIL', 'JIRA_API_TOKEN', 'JIRA_SITE', 'JIRA_PROJECT_KEY'],
  },
  github: {
    uses: [{ who: 'Developer', what: 'lee el código, los issues y los pull requests del repositorio (solo lectura).' }],
    settings: ['GITHUB_PAT'],
    without: 'Sin el token, el Developer planifica solo con el texto de la tarea.',
    note: 'El clone y el pull usan las credenciales de Git de la máquina, que no se prueban aquí.',
  },
}

/** The frontend's own words about a connection, by its id; null for one it does not know. */
export function guideOf(id: string): Guide | null {
  return GUIDES[id] ?? null
}
