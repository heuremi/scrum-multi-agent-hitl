import { ChoiceRow } from '../ui/Choices'
import '../ui/questions.css'
import type { Question } from './model'

type Props = {
  name: string
  question: Question
  /** The ids of the marked options. */
  value: string[]
  missing: boolean
  onChange: (value: string[]) => void
}

/** A question answered by marking one option or more. */
export default function MultipleChoice({ name, question, value, missing, onChange }: Props) {
  function toggle(id: string) {
    const marked = value.includes(id) ? value.filter((other) => other !== id) : [...value, id]
    // Kept in the order of the question, whatever the order of the clicks.
    onChange(question.options.filter((option) => marked.includes(option.id)).map((option) => option.id))
  }

  return (
    <fieldset
      className={`question ${missing ? 'question--missing' : ''}`.trim()}
      data-question={question.id}
      aria-invalid={missing || undefined}
      aria-describedby={missing ? `${name}-missing` : undefined}
    >
      <legend className="question__text">{question.text}</legend>
      {missing && (
        <p className="question__missing" id={`${name}-missing`}>
          Marca al menos una.
        </p>
      )}
      <div className="question__options">
        {question.options.map((option) => (
          <ChoiceRow
            key={option.id}
            type="checkbox"
            name={name}
            checked={value.includes(option.id)}
            label={option.text}
            onChange={() => toggle(option.id)}
          />
        ))}
      </div>
    </fieldset>
  )
}
