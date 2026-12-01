import { useEffect } from 'react'

/**
 * Brings the station that waits for the human into view when a new question arrives, if it starts low on the screen:
 * on a phone the stations already decided push it below the fold.
 */
export function useBringIntoView(titleId: string | null, question: string) {
  useEffect(() => {
    const station = titleId ? document.getElementById(titleId)?.closest('li') : null
    if (!station || station.getBoundingClientRect().top < window.innerHeight * 0.75) {
      return
    }
    station.scrollIntoView?.({ block: 'start' })
    window.scrollBy?.(0, -16)
  }, [titleId, question])
}
