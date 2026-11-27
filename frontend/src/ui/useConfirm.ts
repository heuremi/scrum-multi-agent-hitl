import { useEffect, useRef, useState } from 'react'

/** Which action waits for confirmation; cancelling puts focus back on the button that asked. */
export function useConfirm<A extends string>() {
  const [confirming, setConfirming] = useState<A | null>(null)
  const triggers = useRef(new Map<A, HTMLButtonElement | null>())
  const restore = useRef<A | null>(null)

  useEffect(() => {
    if (confirming === null && restore.current) {
      triggers.current.get(restore.current)?.focus()
      restore.current = null
    }
  }, [confirming])

  return {
    confirming,
    ask: (action: A) => setConfirming(action),
    cancel: () => {
      restore.current = confirming
      setConfirming(null)
    },
    trigger: (action: A) => (button: HTMLButtonElement | null) => {
      triggers.current.set(action, button)
    },
  }
}
