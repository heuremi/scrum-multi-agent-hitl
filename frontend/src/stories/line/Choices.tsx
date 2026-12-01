import { dontKnow, pick, UNKNOWN, write, type Choice } from '../model/answers'
import type { Question } from '../model/backlog'

type Props = {
  id: string
  question: Question
  choice: Choice
  problem: string | null
  disabled: boolean
  onChange: (choice: Choice) => void
}

/** One question of the PO: its options as rows to choose, another answer written, or "No sé". */
export default function Choices({ id, question, choice, problem, disabled, onChange }: Props) {
  const several = question.multi_select
  const type = several ? 'checkbox' : 'radio'
  const open = question.options.length === 0

  return (
    <fieldset
      className="ask__question"
      id={id}
      disabled={disabled}
      aria-invalid={problem ? true : undefined}
      aria-describedby={problem ? `${id}-problem` : undefined}
    >
      <legend className="ask__legend">
        <span className="ask__text">
          <span className="ask__topic">{question.header}</span> {question.question}
        </span>
        {several && <span className="ask__how">Puedes elegir varias.</span>}
      </legend>
      <div className="ask__options">
        {question.options.map((option) => (
          <Row
            key={option.label}
            type={type}
            name={id}
            checked={choice.selected.includes(option.label)}
            label={option.label}
            description={option.description}
            onChange={() => onChange(pick(question, choice, option.label))}
          />
        ))}
        {!open && (
          <Row
            type={type}
            name={id}
            checked={choice.writing}
            label="Otra respuesta"
            onChange={() => onChange(write(question, choice, !choice.writing))}
          />
        )}
        {(open || choice.writing) && (
          <textarea
            className="input ask__other"
            rows={2}
            value={choice.other}
            placeholder={open ? 'Escribe tu respuesta' : 'Escribe la otra respuesta'}
            aria-label={`Tu respuesta: ${question.question}`}
            onChange={(event) => onChange({ ...choice, other: event.target.value, writing: true, unknown: false })}
          />
        )}
        <Row
          type={open ? 'checkbox' : type}
          name={id}
          checked={choice.unknown}
          label={UNKNOWN}
          description="Queda pendiente para resolver con el cliente."
          onChange={() => onChange(choice.unknown ? { ...choice, unknown: false, writing: open } : dontKnow(choice))}
        />
      </div>
      {problem && (
        <p className="ask__problem" id={`${id}-problem`}>
          {problem}
        </p>
      )}
    </fieldset>
  )
}

type RowProps = {
  type: 'radio' | 'checkbox'
  name: string
  checked: boolean
  label: string
  description?: string
  onChange: () => void
}

/** A choosable row: the whole row is the control, and its mark fills like a station when chosen. */
function Row({ type, name, checked, label, description, onChange }: RowProps) {
  return (
    <label className={`choice choice--${type}`}>
      <input className="choice__input" type={type} name={name} checked={checked} onChange={onChange} />
      <span className="choice__mark" aria-hidden="true" />
      <span className="choice__text">
        <span className="choice__label">{label}</span>
        {description && <span className="choice__description">{description}</span>}
      </span>
    </label>
  )
}
