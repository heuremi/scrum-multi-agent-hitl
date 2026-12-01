import type { Station } from '../model/line'

/** The topic of a station, in the small capitals at the left of its card. */
export function topicOf(station: Station): string {
  switch (station.kind) {
    case 'context':
      return 'Contexto'
    case 'goal':
      return 'Objetivo'
    case 'writing':
    case 'pending':
      return 'Historias'
    case 'story':
    case 'saved':
      return 'Historia'
    case 'run':
      return 'Ahora'
    case 'close':
      return 'Cierre'
  }
}

/** A name for the station that stays the same while the run moves. */
export function keyOf(station: Station): string {
  return station.kind === 'story' || station.kind === 'saved' ? station.story.id : station.kind
}
