import Markdown from '../../ui/Markdown'
import { proposalOf } from '../model/question'
import CandidateList from './CandidateList'
import EstimateTable from './EstimateTable'
import TaskTable from './TaskTable'
import Verbatim from '../../ui/Verbatim'

/** The proposal waiting for an answer, laid out by kind; shown as written when its text is unknown. */
export default function CurrentProposal({ question }: { question: string }) {
  const proposal = proposalOf(question)
  if (!proposal) {
    return <Verbatim text={question} open />
  }
  return (
    <div className="proposal">
      {proposal.kind === 'goal' && <p className="proposal__goal">{proposal.goal}</p>}
      {proposal.kind === 'candidates' && <CandidateList stories={proposal.stories} />}
      {proposal.kind === 'estimate' && <EstimateTable proposal={proposal} />}
      {proposal.kind === 'tasks' && <TaskTable proposal={proposal} />}
      {'notes' in proposal && proposal.notes && (
        <div className="proposal__notes">
          <h3 className="proposal__label">Notas del Developer</h3>
          <Markdown>{proposal.notes}</Markdown>
        </div>
      )}
      <Verbatim text={question} />
    </div>
  )
}
