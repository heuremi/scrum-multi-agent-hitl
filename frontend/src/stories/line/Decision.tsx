import ReplyForm from '../../ui/ReplyForm'
import RetryActions from '../../ui/RetryActions'
import SystemNote from '../../ui/SystemNote'
import { APPROVE, REJECT, type Prompt } from '../model/question'
import { useAbandon, useAnswer, useRetry, type Reply } from '../queries'
import type { Live, OnHint } from './live'

const ABANDON = '¿Abandonar la generación del backlog? Se cierra sin guardar sus historias; después puedes generarlo de nuevo.'

type Props<P> = { prompt: P; live: Live; onHint: OnHint }

/** Approve the Product Goal or ask for changes; on the last proposal, the text written is the goal itself. */
export function GoalDecision({ prompt, live, onHint }: Props<Extract<Prompt, { kind: 'goal' }>>) {
  const reply = useReply(live)
  if (!live.run.mine) {
    return <OtherMachine />
  }
  return (
    <ReplyForm
      {...reply.form}
      placeholder={prompt.last ? 'Escribe el Product Goal que quieres' : 'Describe los cambios que quieres en el Product Goal'}
      submitLabel={prompt.last ? 'Usar mi Product Goal' : 'Pedir cambios'}
      shortcutHint={`${modKey()} + Enter para ${prompt.last ? 'usarlo' : 'pedir cambios'}`}
      onHint={onHint}
      approve={{ label: 'Aprobar', approving: reply.sendingWord(APPROVE), onApprove: () => reply.send(APPROVE) }}
    />
  )
}

/** Approve, reject or change the story in review. */
export function StoryDecision({ prompt, live, onHint }: Props<Extract<Prompt, { kind: 'review' }>>) {
  const reply = useReply(live)
  if (!live.run.mine) {
    return <OtherMachine />
  }
  // A word joiner after each hyphen keeps the key whole when the placeholder wraps.
  const key = prompt.story.id.replaceAll('-', '-\u2060')
  return (
    <ReplyForm
      {...reply.form}
      placeholder={`Describe los cambios que quieres en ${key}`}
      submitLabel="Pedir cambios"
      shortcutHint={`${modKey()} + Enter para pedir cambios`}
      onHint={onHint}
      approve={{ label: 'Aprobar', approving: reply.sendingWord(APPROVE), onApprove: () => reply.send(APPROVE) }}
      reject={{ label: 'Rechazar', pending: reply.sendingWord(REJECT), onClick: () => reply.send(REJECT) }}
    />
  )
}

/** A question this screen does not know: answered with a text, as the PO asked it. */
export function TextDecision({ live, onHint }: { live: Live; onHint: OnHint }) {
  const reply = useReply(live)
  if (!live.run.mine) {
    return <OtherMachine />
  }
  return <ReplyForm {...reply.form} placeholder="Escribe tu respuesta al PO" submitLabel="Responder" onHint={onHint} />
}

/** A step that was cut: repeat it or abandon the generation. */
export function Stopped({ live }: { live: Live }) {
  const retry = useRetry()
  const abandon = useAbandon()
  const { run, history } = live
  return (
    <>
      <SystemNote>
        El paso se cortó: falló mientras el PO trabajaba o se cerró la API.{' '}
        {run.mine ? 'Reintentar repite el paso que se cortó.' : 'La máquina que lo empezó puede reintentarlo.'}
      </SystemNote>
      {run.mine && (
        <RetryActions
          retrying={retry.isPending}
          abandoning={abandon.isPending}
          error={retry.error ?? abandon.error}
          abandonQuestion={ABANDON}
          onRetry={() => retry.mutate(undefined, { onSuccess: history.retried })}
          onAbandon={() => abandon.mutate()}
        />
      )}
    </>
  )
}

/** Sends a text reply and remembers it; the form's shared props, and which quick reply is on its way. */
function useReply(live: Live) {
  const answer = useAnswer()
  const abandon = useAbandon()
  const question = live.run.question ?? ''
  const pendingText = (variables: Reply | undefined) => (variables && 'answer' in variables ? variables.answer : null)
  const send = (text: string) =>
    answer.mutate({ answer: text }, { onSuccess: () => live.history.answered({ question, answer: text }) })
  const sendingWord = (word: string) => answer.isPending && pendingText(answer.variables) === word
  return {
    send,
    sendingWord,
    form: {
      className: 'decision',
      avatar: false,
      sending: answer.isPending && ![APPROVE, REJECT].includes(pendingText(answer.variables) ?? ''),
      abandoning: abandon.isPending,
      error: answer.error ?? abandon.error,
      abandonQuestion: ABANDON,
      onSend: send,
      onAbandon: () => abandon.mutate(),
    },
  }
}

function OtherMachine() {
  return <SystemNote>La respuesta se da desde la máquina que conduce esta generación.</SystemNote>
}

function modKey(): string {
  return typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.userAgent) ? '⌘' : 'Ctrl'
}
