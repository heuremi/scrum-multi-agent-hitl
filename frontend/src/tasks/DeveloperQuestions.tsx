import QuestionsForm from '../ui/QuestionsForm'
import { useAbandon, useAnswer } from './queries'
import type { Action, Development } from './status'

type Props = { development: Development; abandonQuestion: string; onHint: (action: Action | null) => void }

/** What the Developer asks while it plans or codes. */
export default function DeveloperQuestions({ development, abandonQuestion, onHint }: Props) {
  const answer = useAnswer(development.task_key)
  const abandon = useAbandon(development.task_key)
  return (
    <QuestionsForm
      questions={development.questions}
      mine={development.mine}
      agent="El Developer"
      unknownNote="El Developer decide y deja escrito el supuesto."
      elsewhere="La respuesta se da desde la máquina donde corre este desarrollo."
      abandonQuestion={abandonQuestion}
      send={{ start: (answers) => answer.mutate(answers), pending: answer.isPending, error: answer.error }}
      abandon={{ start: () => abandon.mutate(), pending: abandon.isPending, error: abandon.error }}
      onHint={onHint}
    />
  )
}
