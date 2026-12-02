import type { components } from '../api/schema'

export type Question = components['schemas']['Question']
export type Answer = components['schemas']['Answer']

/** How the human answers one question: the options chosen, another answer written, or "No sé". */
export type Choice = { selected: string[]; writing: boolean; other: string; unknown: boolean }

/** The backend's word for an answer the human does not know; the client answers it later. */
export const UNKNOWN = 'No sé'

/** Nothing chosen yet; a question without options can only be answered by writing (or "No sé"). */
export function emptyChoice(question: Question): Choice {
  return { selected: [], writing: question.options.length === 0, other: '', unknown: false }
}

/** Choose an option: it replaces the answer when only one fits, and toggles when several do. */
export function pick(question: Question, choice: Choice, label: string): Choice {
  if (!question.multi_select) {
    return { ...choice, selected: [label], writing: false, unknown: false }
  }
  const chosen = choice.selected.includes(label)
    ? choice.selected.filter((item) => item !== label)
    : [...choice.selected, label]
  const order = question.options.map((option) => option.label)
  return { ...choice, selected: order.filter((item) => chosen.includes(item)), unknown: false }
}

/** Write another answer: it replaces the options when only one fits, and joins them when several do. */
export function write(question: Question, choice: Choice, on = true): Choice {
  if (!question.multi_select) {
    return { ...choice, selected: [], writing: true, unknown: false }
  }
  return { ...choice, writing: on, unknown: false }
}

export function dontKnow(choice: Choice): Choice {
  return { ...choice, selected: [], writing: false, unknown: true }
}

/** What is missing before the answer can be sent, in the human's words, or null when it is complete. */
export function problemOf(choice: Choice): string | null {
  if (choice.unknown) {
    return null
  }
  if (choice.writing && !choice.other.trim()) {
    return choice.selected.length ? 'Escribe la otra respuesta o desmárcala.' : 'Escribe tu respuesta.'
  }
  if (!choice.selected.length && !choice.writing) {
    return `Elige una opción, escribe otra respuesta o marca «${UNKNOWN}».`
  }
  return null
}

export function answerOf(choice: Choice): Answer {
  if (choice.unknown) {
    return { selected: [], other: '', unknown: true }
  }
  return { selected: choice.selected, other: choice.writing ? choice.other.trim() : '', unknown: false }
}

/** The answer in one line, as the backend writes it for the Product Owner. */
export function answerText(answer: Answer): string {
  if (answer.unknown) {
    return UNKNOWN
  }
  return [...answer.selected, ...(answer.other ? [answer.other] : [])].join(', ')
}
