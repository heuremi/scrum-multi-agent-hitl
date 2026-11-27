import { APPROVAL, proposalOf } from '../model/question'
import { topicOf } from '../model/topics'
import type { Live } from './live'

/** The human's last change request for this same proposal, so the new round reads as an answer to it. */
export default function Feedback({ live }: { live: Live }) {
  const { turns } = live.history
  const last = turns[turns.length - 1]
  const current = live.agenda.position
  if (!last?.answer || last.answer === APPROVAL || !current) {
    return null
  }
  const before = proposalOf(last.question)
  const same =
    before &&
    topicOf(current.step) === topicOf(before.kind) &&
    (before.kind !== 'tasks' || before.story.key === current.story?.key)
  if (!same) {
    return null
  }
  return (
    <p className="feedback">
      <span className="feedback__label">Pediste cambios</span>
      <span className="feedback__text">{last.answer}</span>
    </p>
  )
}
