export type Hint<A extends string> = (action: A | null) => void

/** Lights up the map line of an action while its button is pointed at or focused. */
export function hintProps<A extends string>(onHint: Hint<A> | undefined, action: A) {
  return {
    onMouseEnter: () => onHint?.(action),
    onMouseLeave: () => onHint?.(null),
    onFocus: () => onHint?.(action),
    onBlur: () => onHint?.(null),
  }
}
