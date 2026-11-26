import { outcomeLabel, statusLabel, toneOf, type Development } from './status'

export default function StatusBadge({ development }: { development: Development }) {
  const outcome = development.status === 'finished' ? outcomeLabel(development.outcome) : null
  return (
    <span className={`status status--${toneOf(development)}`}>
      <span className="status__mark" aria-hidden="true" />
      <span>{statusLabel(development)}</span>
      {outcome && <span className="status__note">{outcome}</span>}
    </span>
  )
}
