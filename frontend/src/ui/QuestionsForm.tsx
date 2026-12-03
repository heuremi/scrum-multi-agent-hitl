import { useId, useState, type FocusEvent, type SubmitEvent } from 'react'
import { errorMessage } from '../api/client'
import { answerOf, emptyChoice, problemOf, type Answer, type Choice, type Question } from './answers'
import Choices from './Choices'
import ConfirmAbandon from './ConfirmAbandon'
import ErrorAlert from './ErrorAlert'
import { hintProps, type Hint } from './hint'
import SystemNote from './SystemNote'
import { useConfirm } from './useConfirm'
import './questions.css'

/** A request the form starts, whether it is on its way and how it failed. */
type Request<T extends unknown[]> = { start: (...args: T) => void; pending: boolean; error: unknown }

type Props = {
  questions: Question[]
  mine: boolean
  /** Who goes on once answered, as it starts a sentence: «El PO», «El Developer». */
  agent: string
  unknownNote: string
  /** What a run of another machine says instead of the form. */
  elsewhere: string
  abandonQuestion: string
  send: Request<[answers: Answer[]]>
  abandon: Request<[]>
  onHint?: Hint<'answer' | 'abandon'>
}

/** What an agent asks while it works: each question with its options, another answer, or "No sé". */
export default function QuestionsForm({ questions, mine, agent, unknownNote, elsewhere, abandonQuestion, send, abandon, onHint }: Props) {
  const [choices, setChoices] = useState<Choice[]>(() => questions.map(emptyChoice))
  const [checked, setChecked] = useState(false)
  const confirm = useConfirm<'abandon'>()
  const id = useId()
  const busy = send.pending || abandon.pending
  const problems = choices.map(problemOf)
  const count = questions.length

  if (!mine) {
    return (
      <>
        <ul className="asked-list">
          {questions.map((question, index) => (
            <li key={index}>
              <span className="ask__topic">{question.header}</span> {question.question}
            </li>
          ))}
        </ul>
        <SystemNote>{elsewhere}</SystemNote>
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
    send.start(choices.map(answerOf))
  }

  return (
    <form className="ask" onSubmit={submit} onFocus={liftClear} noValidate>
      <div className="ask__plane">
        {questions.map((question, index) => (
          <Choices
            key={index}
            id={`${id}-${index}`}
            question={question}
            choice={choices[index]}
            problem={checked ? problems[index] : null}
            disabled={busy}
            unknownNote={unknownNote}
            onChange={(next) => setChoices((all) => all.map((choice, at) => (at === index ? next : choice)))}
          />
        ))}
        {send.error != null && <ErrorAlert>{errorMessage(send.error)}</ErrorAlert>}
        {abandon.error != null && <ErrorAlert>{errorMessage(abandon.error)}</ErrorAlert>}
      </div>
      {confirm.confirming ? (
        <ConfirmAbandon
          question={abandonQuestion}
          pending={abandon.pending}
          onCancel={() => {
            confirm.cancel()
            onHint?.(null)
          }}
          onConfirm={() => abandon.start()}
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
            {count === 1 ? `${agent} sigue cuando respondas.` : `${agent} sigue cuando respondas las ${count}.`}
          </span>
          <button className="button foot__primary" disabled={busy} {...hintProps(onHint, 'answer')}>
            {send.pending ? 'Enviando…' : count === 1 ? 'Enviar respuesta' : 'Enviar respuestas'}
          </button>
        </div>
      )}
    </form>
  )
}

/** A text field scrolls only its caret into view, so it can stop under the pinned send row: lift it clear (WCAG 2.4.11). */
function liftClear(event: FocusEvent<HTMLFormElement>) {
  const field = event.target
  const foot = event.currentTarget.querySelector(':scope > .foot')
  if (!(field instanceof HTMLTextAreaElement) || !foot) {
    return
  }
  requestAnimationFrame(() => {
    const covered = field.getBoundingClientRect().bottom - foot.getBoundingClientRect().top
    if (covered > 0) {
      window.scrollBy(0, covered + 16)
    }
  })
}
