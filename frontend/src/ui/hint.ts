import type { FocusEvent, PointerEvent } from 'react'

export type Hint<A extends string> = (action: A | null) => void

// a tap fires no leave and may focus the button, so a touch would leave the line lit after the tap
const byMouse = (event: PointerEvent) => event.pointerType === 'mouse'

function byKeyboard(event: FocusEvent<HTMLElement>) {
  try {
    return event.currentTarget.matches(':focus-visible')
  } catch {
    return true
  }
}

/** Lights up the map line of an action while its button is pointed at with a mouse or focused from the keyboard. */
export function hintProps<A extends string>(onHint: Hint<A> | undefined, action: A) {
  return {
    onPointerEnter: (event: PointerEvent) => byMouse(event) && onHint?.(action),
    onPointerLeave: (event: PointerEvent) => byMouse(event) && onHint?.(null),
    onFocus: (event: FocusEvent<HTMLElement>) => byKeyboard(event) && onHint?.(action),
    onBlur: () => onHint?.(null),
  }
}
