import type { Station } from '../model/line'
import type { Live } from './live'

/** Whether a decided station keeps more behind its state: the context's answers, the whole goal, a story, the summary. */
export function hasMore(station: Station, live: Live): boolean {
  if (station.state !== 'done') {
    return false
  }
  switch (station.kind) {
    case 'context':
    case 'saved':
      return true
    case 'goal':
      return Boolean(goalOf(live))
    case 'close':
      return Boolean(live.run.summary)
    default:
      return false
  }
}

export function goalOf(live: Live): string | null {
  return live.backlog.product_goal || live.progress.goal || null
}

export function moreId(key: string): string {
  return `station-${key}-more`
}
