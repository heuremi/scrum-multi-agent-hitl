import ReplyForm from '../../ui/ReplyForm'
import RetryActions from '../../ui/RetryActions'
import SystemNote from '../../ui/SystemNote'
import { APPROVAL } from '../model/question'
import { useAbandon, useAnswer, useRetry } from '../queries'
import DeveloperQuestions from './DeveloperQuestions'
import type { Live, OnHint } from './live'

/** Approve or ask for changes in the waiting proposal, or answer the Developer's questions; only the machine that drives the planning can. */
export function Decision({ live, onHint }: { live: Live; onHint: OnHint }) {
  const { planning } = live.sprint
  const answer = useAnswer()
  const abandon = useAbandon()
  const question = planning.question ?? ''

  if (planning.questions.length > 0) {
    return (
      <DeveloperQuestions
        key={JSON.stringify(planning.questions)}
        live={live}
        abandonQuestion={abandonQuestion(live)}
        onHint={onHint}
      />
    )
  }
  if (!planning.mine) {
    return <SystemNote>La respuesta se da desde la máquina que conduce este planning.</SystemNote>
  }
  return (
    <ReplyForm
      className="decision"
      avatar={false}
      placeholder="Describe los cambios que quieres en esta propuesta"
      submitLabel="Pedir cambios"
      shortcutHint={`${isMac() ? '⌘' : 'Ctrl'} + Enter para pedir cambios`}
      sending={answer.isPending && answer.variables !== APPROVAL}
      abandoning={abandon.isPending}
      error={answer.error ?? abandon.error}
      abandonQuestion={abandonQuestion(live)}
      onSend={(text) => answer.mutate(text, { onSuccess: () => live.history.answered(question, text) })}
      onAbandon={() => abandon.mutate()}
      onHint={onHint}
      approve={{
        label: 'Aprobar',
        approving: answer.isPending && answer.variables === APPROVAL,
        onApprove: () => answer.mutate(APPROVAL, { onSuccess: () => live.history.answered(question, APPROVAL) }),
      }}
    />
  )
}

/** A step that was cut: repeat it or abandon the planning. */
export function Stopped({ live }: { live: Live }) {
  const { planning } = live.sprint
  const retry = useRetry()
  const abandon = useAbandon()
  return (
    <>
      <SystemNote>
        El paso se cortó: falló mientras los agentes trabajaban o se cerró la API.{' '}
        {planning.mine ? 'Reintentar repite el paso que se cortó.' : 'La máquina que lo empezó puede reintentarlo.'}
      </SystemNote>
      {planning.mine && (
        <RetryActions
          retrying={retry.isPending}
          abandoning={abandon.isPending}
          error={retry.error ?? abandon.error}
          abandonQuestion={abandonQuestion(live)}
          onRetry={() => retry.mutate(undefined, { onSuccess: live.history.retried })}
          onAbandon={() => abandon.mutate()}
        />
      )}
    </>
  )
}

function abandonQuestion(live: Live): string {
  return `¿Abandonar el planning del Sprint ${live.sprint.number}? Se cierra sin terminar; después puedes empezar otro.`
}

function isMac(): boolean {
  return typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.userAgent)
}
