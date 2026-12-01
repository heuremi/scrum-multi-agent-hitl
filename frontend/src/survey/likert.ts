// Sample content for the survey mockup; the real statements come with Trello #82.

import type { Tone } from '../ui/StatusBadge'

export const SCALE = [
  'Muy en desacuerdo',
  'En desacuerdo',
  'Ni de acuerdo ni en desacuerdo',
  'De acuerdo',
  'Muy de acuerdo',
] as const

export const STATEMENTS = [
  { id: 'session', text: 'La sesión fue buena' },
  { id: 'useful', text: 'El agente me fue útil' },
  { id: 'trust', text: 'Confío en el trabajo del agente' },
] as const

export type StatementId = (typeof STATEMENTS)[number]['id']

/** Point chosen for each statement, from 1 to the length of the scale. */
export type Answers = Partial<Record<StatementId, number>>

/** The session the survey asks about, such as a task development, and how it ended. */
export type SurveySession = {
  flow: string
  key: string
  outcome?: { tone: Tone; label: string; note?: string }
}
