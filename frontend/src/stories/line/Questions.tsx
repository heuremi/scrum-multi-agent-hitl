import QuestionsForm from '../../ui/QuestionsForm'
import { wordsOf } from '../model/flow'
import { useAbandon, useAnswer } from '../queries'
import type { Live } from './live'

/** What the PO asks while it works. */
export default function Questions({ live }: { live: Live }) {
  const { run, history } = live
  const answer = useAnswer()
  const abandon = useAbandon()
  const words = wordsOf(run.flow)
  return (
    <QuestionsForm
      questions={run.questions}
      mine={run.mine}
      agent="El PO"
      unknownNote="Queda pendiente para resolver con el cliente."
      elsewhere={words.elsewhere}
      abandonQuestion={words.abandonQuestion}
      send={{
        start: (answers) =>
          answer.mutate(
            { answers },
            { onSuccess: () => history.answered({ question: run.question ?? '', questions: run.questions, answers }) },
          ),
        pending: answer.isPending,
        error: answer.error,
      }}
      abandon={{ start: () => abandon.mutate(), pending: abandon.isPending, error: abandon.error }}
    />
  )
}
