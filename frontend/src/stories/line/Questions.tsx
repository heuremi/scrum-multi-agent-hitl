import { useId, useState, type FocusEvent, type SubmitEvent } from 'react'
import { errorMessage } from '../../api/client'
import ConfirmAbandon from '../../ui/ConfirmAbandon'
import ErrorAlert from '../../ui/ErrorAlert'
import SystemNote from '../../ui/SystemNote'
import { useConfirm } from '../../ui/useConfirm'
import { answerOf, emptyChoice, problemOf, type Choice } from '../../ui/answers'
import Choices from '../../ui/Choices'
import { useAbandon, useAnswer } from '../queries'
import type { Live } from './live'

const ABANDON = '¿Abandonar la generación del backlog? Se cierra sin guardar sus historias; después puedes generarlo de nuevo.'

/** What the PO asks while it works: each question with its options, another answer, or "No sé". */
export default function Questions({ live }: { live: Live }) {
  const { run, history } = live
  const [choices, setChoices] = useState<Choice[]>(() => run.questions.map(emptyChoice))
  const [checked, setChecked] = useState(false)
  const answer = useAnswer()
  const abandon = useAbandon()
  const confirm = useConfirm<'abandon'>()
  const id = useId()
  const busy = answer.isPending || abandon.isPending
  const problems = choices.map(problemOf)
  const count = run.questions.length

  if (!run.mine) {
    return (
      <>
        <ul className="asked-list">
          {run.questions.map((question, index) => (
            <li key={index}>
              <span className="ask__topic">{question.header}</span> {question.question}
            </li>
          ))}
        </ul>
        <SystemNote>La respuesta se da desde la máquina que conduce esta generación.</SystemNote>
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
    const answers = choices.map(answerOf)
    answer.mutate(
      { answers },
      { onSuccess: () => history.answered({ question: run.question ?? '', questions: run.questions, answers }) },
    )
  }

  return (
    <form className="ask" onSubmit={submit} onFocus={liftClear} noValidate>
      <div className="ask__plane">
        {run.questions.map((question, index) => (
          <Choices
            key={index}
            id={`${id}-${index}`}
            question={question}
            choice={choices[index]}
            problem={checked ? problems[index] : null}
            disabled={busy}
            unknownNote="Queda pendiente para resolver con el cliente."
            onChange={(next) => setChoices((all) => all.map((choice, at) => (at === index ? next : choice)))}
          />
        ))}
        {answer.error != null && <ErrorAlert>{errorMessage(answer.error)}</ErrorAlert>}
        {abandon.error != null && <ErrorAlert>{errorMessage(abandon.error)}</ErrorAlert>}
      </div>
      {confirm.confirming ? (
        <ConfirmAbandon question={ABANDON} pending={abandon.isPending} onCancel={confirm.cancel} onConfirm={() => abandon.mutate()} />
      ) : (
        <div className="foot">
          <button
            ref={confirm.trigger('abandon')}
            type="button"
            className="button button--quiet-danger"
            disabled={busy}
            onClick={() => confirm.ask('abandon')}
          >
            Abandonar
          </button>
          <span className="foot__hint">
            {count === 1 ? 'El PO sigue cuando respondas.' : `El PO sigue cuando respondas las ${count}.`}
          </span>
          <button className="button foot__primary" disabled={busy}>
            {answer.isPending ? 'Enviando…' : count === 1 ? 'Enviar respuesta' : 'Enviar respuestas'}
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
