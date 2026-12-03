import QuestionsForm from '../../ui/QuestionsForm'
import { useAbandon, useAnswer } from '../queries'
import type { Live } from './live'

const ABANDON = '¿Abandonar la generación del backlog? Se cierra sin guardar sus historias; después puedes generarlo de nuevo.'

/** What the PO asks while it works. */
export default function Questions({ live }: { live: Live }) {
  const { run, history } = live
  const answer = useAnswer()
  const abandon = useAbandon()
  return (
    <QuestionsForm
      questions={run.questions}
      mine={run.mine}
      agent="El PO"
      unknownNote="Queda pendiente para resolver con el cliente."
      elsewhere="La respuesta se da desde la máquina que conduce esta generación."
      abandonQuestion={ABANDON}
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
