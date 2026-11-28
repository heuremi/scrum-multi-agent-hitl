import type { ReactNode } from 'react'

export default function SystemNote({ live = false, children }: { live?: boolean; children: ReactNode }) {
  return (
    <p className="system-note" role={live ? 'status' : undefined}>
      {live && <span className="live__dot" aria-hidden="true" />}
      <span>{children}</span>
    </p>
  )
}
