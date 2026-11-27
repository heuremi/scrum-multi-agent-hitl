import { proposalOf } from '../model/question'
import type { Topic } from '../model/topics'
import type { Live } from './live'

/** A station's title; while a story is broken down, How names that story. */
export default function StopTitle({ topic, title, live }: { topic: Topic; title: string; live: Live }) {
  const proposal = live.agenda.stateOf(topic) === 'current' ? proposalOf(live.sprint.planning.question) : null
  if (topic === 'how' && proposal?.kind === 'tasks') {
    return (
      <>
        {title} · <span className="stop__key">{proposal.story.key}</span> {proposal.story.title}
      </>
    )
  }
  return title
}
