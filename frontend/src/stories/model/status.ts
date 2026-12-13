import type { Tone } from '../../ui/StatusBadge'
import type { StoryRun } from './backlog'
import { wordsOf } from './flow'

/** The sign next to the page title: how the current run is. */
export function badgeOf(run: StoryRun): { tone: Tone; label: string; note: string | null } {
  switch (run.status) {
    case 'running':
      return { tone: 'running', label: 'PO trabajando', note: null }
    case 'waiting':
      return { tone: 'waiting', label: run.mine ? 'Espera tu respuesta' : 'Espera respuesta', note: null }
    case 'stopped':
      return { tone: 'stopped', label: 'Detenido', note: null }
    case 'finished':
      return { tone: 'completed', label: 'Terminado', note: run.flow === 'generate' ? 'Backlog generado' : null }
    case 'abandoned':
      return { tone: 'abandoned', label: 'Abandonado', note: wordsOf(run.flow).abandoned }
  }
}

/** The state of the current station in words. */
export function currentText(run: StoryRun): string {
  switch (run.status) {
    case 'running':
      return 'Trabajando'
    case 'waiting':
      return run.mine ? 'Espera tu respuesta' : 'Espera respuesta'
    case 'stopped':
      return 'Detenido'
    case 'abandoned':
      return 'Abandonado aquí'
    case 'finished':
      return 'Terminado'
  }
}

/** The color of the current station's dot. */
export function toneOf(run: StoryRun): string {
  return run.status === 'finished' ? 'done' : run.status
}
