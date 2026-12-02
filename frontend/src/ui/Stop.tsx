import type { ReactNode } from 'react'
import './agenda.css'

/** Where a station is on the line: behind, the current one, or still ahead. */
export type StopState = 'done' | 'current' | 'ahead'

type Props = {
  /** The id of the station's title, which names the station for assistive technology and can take focus from a script. */
  id: string
  label: string
  title: ReactNode
  state: StopState
  /** The color of the current station: running, waiting, stopped, abandoned or done. */
  tone: string
  /** The rail from this station lights up while the action that leaves it is pointed at. */
  leadsOn?: boolean
  /** The station waits for this person's answer, so its card takes the waiting tint. */
  yours?: boolean
  aside: ReactNode
  children?: ReactNode
}

/** One station of an agenda: its dot on the rail and its card with the topic, the title, the state and what it shows. */
export default function Stop({ id, label, title, state, tone, leadsOn = false, yours = false, aside, children }: Props) {
  return (
    <li
      className={`stop stop--${state} stop--tone-${tone} ${leadsOn ? 'stop--leads' : ''} ${yours ? 'stop--yours' : ''}`}
      aria-current={state === 'current' ? 'step' : undefined}
      aria-labelledby={id}
    >
      <span className="stop__rail" aria-hidden="true">
        <span className="stop__dot" />
      </span>
      <section className="stop__card">
        <header className="stop__head">
          <span className="stop__topic">{label}</span>
          <h2 className="stop__title" id={id} tabIndex={-1}>
            {title}
          </h2>
          <div className="stop__aside">{aside}</div>
        </header>
        {children}
      </section>
    </li>
  )
}
