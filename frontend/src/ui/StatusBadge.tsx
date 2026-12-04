export type Tone = 'running' | 'waiting' | 'stopped' | 'completed' | 'failed' | 'abandoned' | 'pending'

type Props = {
  tone: Tone
  label: string
  note?: string | null
  /** Announces each change to screen readers: use it once per page, on the heading's sign. */
  live?: boolean
}

export default function StatusBadge({ tone, label, note, live = false }: Props) {
  return (
    <span className={`status status--${tone}`} role={live ? 'status' : undefined}>
      <span className="status__mark" aria-hidden="true" />
      <span>{label}</span>
      {note && <span className="status__note">{note}</span>}
    </span>
  )
}
