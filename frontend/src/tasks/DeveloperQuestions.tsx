import { useId, useState, type SubmitEvent } from 'react'
import { errorMessage } from '../api/client'
import { answerOf, emptyChoice, problemOf, type Choice } from '../ui/answers'
import Choices from '../ui/Choices'
import ConfirmAbandon from '../ui/ConfirmAbandon'
import ErrorAlert from '../ui/ErrorAlert'
import { hintProps } from '../ui/hint'
import SystemNote from '../ui/SystemNote'
import { useConfirm } from '../ui/useConfirm'
import { useAbandon, useAnswer } from './queries'
import type { Action, Development } from './status'

const UNKNOWN_NOTE = 'El Developer decide y deja escrito el supuesto.'

type Props = { development: Development; abandonQuestion: string; onHint: (action: Action | null) => void }

/** What the Developer asks while it plans or codes: each question with its options, another answer, or "No sé". */
export default function DeveloperQuestions({ development, abandonQuestion, onHint }: Props) {
  const { questions } = development
  const [choices, setChoices] = useState<Choice[]>(() => questions.map(emptyChoice))
  const [checked, setChecked] = useState(false)
  const answer = useAnswer(development.task_key)
  const abandon = useAbandon(development.task_key)
  const confirm = useConfirm<'abandon'>()
  const id = useId()
  const busy = answer.isPending || abandon.isPending
  const problems = choices.map(problemOf)
  const count = questions.length

  if (!development.mine) {
    return (
      <>
        <ul className="asked-list">
          {questions.map((question, index) => (
            <li key={index}>
              <span className="ask__topic">{question.header}</span> {question.question}
            </li>
          ))}
        </ul>
        <SystemNote>La respuesta se da desde la máquina donde corre este desarrollo.</SystemNote>
      </>
    )
  }

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) {
      return
    }
    const first = problems.findIndex(Boolean)
    if (first !== -1) {
      setChecked(true)
      document.getElementById(`${id}-${first}`)?.querySelector<HTMLElement>('input, textarea')?.focus()
      return
    }
    answer.mutate(choices.map(answerOf))
  }

  return (
    <form className="ask" onSubmit={submit} noValidate>
      <div className="ask__plane">
        {questions.map((question, index) => (
          <Choices
            key={index}
            id={`${id}-${index}`}
            question={question}
            choice={choices[index]}
            problem={checked ? problems[index] : null}
            disabled={busy}
            unknownNote={UNKNOWN_NOTE}
            onChange={(next) => setChoices((all) => all.map((choice, at) => (at === index ? next : choice)))}
          />
        ))}
        {answer.error != null && <ErrorAlert>{errorMessage(answer.error)}</ErrorAlert>}
        {abandon.error != null && <ErrorAlert>{errorMessage(abandon.error)}</ErrorAlert>}
      </div>
      {confirm.confirming ? (
        <ConfirmAbandon
          question={abandonQuestion}
          pending={abandon.isPending}
          onCancel={() => {
            confirm.cancel()
            onHint(null)
          }}
          onConfirm={() => abandon.mutate()}
          hint={hintProps(onHint, 'abandon')}
        />
      ) : (
        <div className="foot">
          <button
            ref={confirm.trigger('abandon')}
            type="button"
            className="button button--quiet-danger"
            disabled={busy}
            onClick={() => confirm.ask('abandon')}
            {...hintProps(onHint, 'abandon')}
          >
            Abandonar
          </button>
          <span className="foot__hint">
            {count === 1 ? 'El Developer sigue cuando respondas.' : `El Developer sigue cuando respondas las ${count}.`}
          </span>
          <button className="button foot__primary" disabled={busy} {...hintProps(onHint, 'answer')}>
            {answer.isPending ? 'Enviando…' : count === 1 ? 'Enviar respuesta' : 'Enviar respuestas'}
          </button>
        </div>
      )}
    </form>
  )
}
