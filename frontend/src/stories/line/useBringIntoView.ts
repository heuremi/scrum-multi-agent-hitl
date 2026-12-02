import { useEffect, useRef } from 'react'

/** On a short window, less than this much of a station in view (px) also counts as starting low. */
const GLIMPSE = 192

/** Brings the station that asks next into view when it starts low (counting what stays pinned at the window's foot), and gives its title the focus a reply took away. */
export function useBringIntoView(titleId: string | null, question: string) {
  const focusOnLine = useRef(false)

  useEffect(() => {
    function note(event: FocusEvent) {
      focusOnLine.current = event.target instanceof Element && event.target.closest('.agenda') !== null
    }
    document.addEventListener('focusin', note)
    return () => document.removeEventListener('focusin', note)
  }, [])

  useEffect(() => {
    const title = titleId ? document.getElementById(titleId) : null
    const station = title?.closest('li')
    if (!title || !station) {
      return
    }
    let gone = false
    // Measured once the fonts are in: before, the line still has the fallback font's heights and the station would end up cut.
    void (document.fonts?.ready ?? Promise.resolve()).then(() => {
      if (gone) {
        return
      }
      const pinned = station.querySelector('.decision, .ask > .foot')
      const covered = pinned && getComputedStyle(pinned).position === 'sticky' ? pinned.getBoundingClientRect().height : 0
      const room = window.innerHeight - covered
      const top = station.getBoundingClientRect().top
      if (top >= room * 0.75 || room - top < GLIMPSE) {
        station.scrollIntoView?.({ block: 'start' })
        window.scrollBy?.(0, -16)
      }
      if (focusOnLine.current && (document.activeElement === null || document.activeElement === document.body)) {
        title.focus({ preventScroll: true })
      }
    })
    return () => {
      gone = true
    }
  }, [titleId, question])
}
