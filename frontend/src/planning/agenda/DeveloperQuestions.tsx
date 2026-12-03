import { answerText, type Answer } from '../../ui/answers'
import QuestionsForm from '../../ui/QuestionsForm'
import { useAbandon, useAnswer } from '../queries'
import type { Live, OnHint } from './live'

type Props = { live: Live; abandonQuestion: string; onHint: OnHint }

/** What the Developer asks while it estimates or breaks a story down. */
export default function DeveloperQuestions({ live, abandonQuestion, onHint }: Props) {
  const { planning } = live.sprint
  const answer = useAnswer()
  const abandon = useAbandon()

  function send(answers: Answer[]) {
    const text = planning.questions.map((question, index) => `${question.question}\n${answerText(answers[index])}`)
    // The answered pause stays in this browser's turns, so the agenda keeps its step while the Developer goes on.
    answer.mutate(answers, { onSuccess: () => live.history.answered(planning.question ?? '', text.join('\n\n')) })
  }

  return (
    <QuestionsForm
      questions={planning.questions}
      mine={planning.mine}
      agent="El Developer"
      unknownNote="El Developer decide y deja escrito el supuesto."
      elsewhere="La respuesta se da desde la máquina que conduce este planning."
      abandonQuestion={abandonQuestion}
      send={{ start: send, pending: answer.isPending, error: answer.error }}
      abandon={{ start: () => abandon.mutate(), pending: abandon.isPending, error: abandon.error }}
      onHint={onHint}
    />
  )
}
