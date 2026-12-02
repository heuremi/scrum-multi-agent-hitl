import Verbatim from '../../ui/Verbatim'
import { APPROVE, REJECT, promptOf, type Prompt } from '../model/question'
import { GoalDecision, StoryDecision } from './Decision'
import type { Live, OnHint } from './live'
import StoryBody from './StoryBody'

type GoalPrompt = Extract<Prompt, { kind: 'goal' }>
type ReviewPrompt = Extract<Prompt, { kind: 'review' }>

/** The Product Goal the PO proposes, to approve or to change. */
export function GoalReview({ prompt, live, onHint }: { prompt: GoalPrompt; live: Live; onHint: OnHint }) {
  return (
    <>
      <Feedback live={live} same={(before) => before.kind === 'goal'} />
      <div className="proposal">
        <p className="proposal__goal">{prompt.goal}</p>
        {prompt.last && (
          <p className="proposal__next">Es la última propuesta: apruébala o escribe tú el Product Goal que quieres.</p>
        )}
        <Verbatim text={live.run.question ?? ''} />
      </div>
      <GoalDecision prompt={prompt} live={live} onHint={onHint} />
    </>
  )
}

/** The story in review, to approve, reject or change. */
export function StoryReview({ prompt, live, onHint }: { prompt: ReviewPrompt; live: Live; onHint: OnHint }) {
  return (
    <>
      <Feedback live={live} same={(before) => before.kind === 'review' && before.story.id === prompt.story.id} />
      <div className="proposal">
        <div className="story-plane">
          <StoryBody story={prompt.story} />
        </div>
        <Verbatim text={live.run.question ?? ''} />
      </div>
      <StoryDecision prompt={prompt} live={live} onHint={onHint} />
    </>
  )
}

/** The human's last change request for this same proposal, so the new version reads as an answer to it. */
function Feedback({ live, same }: { live: Live; same: (before: Prompt) => boolean }) {
  const last = [...live.history.turns].reverse().find((turn) => !turn.stopped)
  const reply = last?.answer?.trim()
  if (!last || !reply || [APPROVE, REJECT].includes(reply.toLowerCase())) {
    return null
  }
  const before = promptOf(last.question)
  if (!before || !same(before)) {
    return null
  }
  return (
    <p className="feedback">
      <span className="feedback__label">Pediste cambios</span>
      <span className="feedback__text">{reply}</span>
    </p>
  )
}
