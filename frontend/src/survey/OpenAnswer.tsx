import { MAX_OPEN_ANSWER, type Question } from './model'

/** From how many characters left the limit is shown. */
const WARN_LEFT = 200

type Props = {
  name: string
  question: Question
  value: string
  missing: boolean
  onChange: (value: string) => void
}

/** A question answered in the person's own words. */
export default function OpenAnswer({ name, question, value, missing, onChange }: Props) {
  const left = MAX_OPEN_ANSWER - value.length
  const notes = [
    !question.required && `${name}-optional`,
    missing && `${name}-missing`,
    left <= WARN_LEFT && `${name}-left`,
  ].filter(Boolean)

  const state = missing ? 'question--missing' : question.required ? '' : 'question--optional'

  return (
    <div className={`question ${state}`.trim()} data-question={question.id}>
      <label className="question__text" htmlFor={name}>
        {question.text}
      </label>
      {!question.required && (
        <span className="question__optional" id={`${name}-optional`}>
          Opcional
        </span>
      )}
      {missing && (
        <p className="question__missing" id={`${name}-missing`}>
          Escribe tu respuesta.
        </p>
      )}
      <textarea
        id={name}
        className="input question__field"
        rows={2}
        maxLength={MAX_OPEN_ANSWER}
        value={value}
        aria-required={question.required || undefined}
        aria-invalid={missing || undefined}
        aria-describedby={notes.join(' ') || undefined}
        onChange={(event) => onChange(event.target.value)}
      />
      {left <= WARN_LEFT && (
        <p className="question__left" id={`${name}-left`} aria-live="polite">
          {left === 0 ? 'Llegaste al máximo de caracteres.' : left === 1 ? 'Queda 1 carácter.' : `Quedan ${left} caracteres.`}
        </p>
      )}
    </div>
  )
}
