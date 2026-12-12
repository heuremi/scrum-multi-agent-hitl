import type { StoryRun } from './backlog'

/** The sentences that name what a run does: generate the backlog, add a story or refine one. */
export type FlowWords = {
  /** Asked before abandoning the run. */
  abandonQuestion: string
  /** Where the answer is given when another machine leads the run. */
  elsewhere: string
  /** The page's notice when another machine leads the run. */
  otherMachine: string
  /** What the close promises while the run is open. */
  closeAhead: string
  /** The note of the page's sign once the run is abandoned: what was not saved. */
  abandoned: string | null
}

const WORDS: Record<StoryRun['flow'], FlowWords> = {
  generate: {
    abandonQuestion: '¿Abandonar la generación del backlog? Se cierra sin guardar sus historias; después puedes generarlo de nuevo.',
    elsewhere: 'La respuesta se da desde la máquina que conduce esta generación.',
    otherMachine: 'Esta generación la conduce otra máquina. Solo esa máquina puede responderla, reintentarla o abandonarla.',
    closeAhead: 'El PO publica en Jira las historias que apruebes.',
    abandoned: null,
  },
  add: {
    abandonQuestion: '¿Abandonar la historia nueva? Se cierra sin guardarla; después puedes pedirla de nuevo.',
    elsewhere: 'La respuesta se da desde la máquina que pidió esta historia.',
    otherMachine: 'Esta historia la pidió otra máquina. Solo esa máquina puede responderla, reintentarla o abandonarla.',
    closeAhead: 'Si apruebas la historia nueva, el PO la publica en Jira.',
    abandoned: 'Historia nueva sin guardar',
  },
  refine: {
    abandonQuestion: '¿Abandonar el refinamiento? Se cierra y la historia queda como estaba.',
    elsewhere: 'La respuesta se da desde la máquina que pidió este refinamiento.',
    otherMachine: 'Este refinamiento lo pidió otra máquina. Solo esa máquina puede responderlo, reintentarlo o abandonarlo.',
    closeAhead: 'Si apruebas los cambios, el PO los publica en Jira.',
    abandoned: 'Refinamiento sin guardar',
  },
}

export function wordsOf(flow: StoryRun['flow']): FlowWords {
  return WORDS[flow]
}
