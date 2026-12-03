import type { CSSProperties } from 'react'
import { NOT_APPLICABLE, type Value } from './model'

type Props = {
  /** The question id: it also finds the question when its answer is missing. */
  id: string
  name: string
  statement: string
  /** The names of the points, from the first one. */
  labels: string[]
  /** The number the first point is sent as. */
  start: number
  /** Adds "No aplica", apart from the scale. */
  notApplicable: boolean
  /** Keeps the place of "No aplica", so every scale of the questionnaire lines up. */
  reserve: boolean
  value: Value | undefined
  /** Shows that the statement still needs an answer. */
  missing: boolean
  onChange: (value: number | typeof NOT_APPLICABLE) => void
}

/** One statement and its scale, drawn as a line of stations over native radio buttons. */
export default function LikertLine({ id, name, statement, labels, start, notApplicable, reserve, value, missing, onChange }: Props) {
  return (
    <fieldset
      className={`question ${missing ? 'question--missing' : ''}`.trim()}
      role="radiogroup"
      data-question={id}
      aria-required="true"
      aria-invalid={missing || undefined}
      aria-describedby={missing ? `${name}-missing` : undefined}
    >
      <legend className="question__text">{statement}</legend>
      {missing && (
        <p className="question__missing" id={`${name}-missing`}>
          Elige una opción.
        </p>
      )}
      <div className={`likert ${notApplicable || reserve ? 'likert--apart' : ''}`.trim()}>
        <div className="likert__line" style={{ '--stops': labels.length } as CSSProperties}>
          {labels.map((label, index) => (
            <Stop
              key={index}
              name={name}
              label={label}
              checked={value === start + index}
              onChange={() => onChange(start + index)}
            />
          ))}
        </div>
        {notApplicable && (
          <Stop
            apart
            name={name}
            label="No aplica"
            checked={value === NOT_APPLICABLE}
            onChange={() => onChange(NOT_APPLICABLE)}
          />
        )}
      </div>
    </fieldset>
  )
}

type StopProps = { name: string; label: string; checked: boolean; apart?: boolean; onChange: () => void }

function Stop({ name, label, checked, apart = false, onChange }: StopProps) {
  return (
    <label className={`likert__stop ${apart ? 'likert__stop--apart' : ''}`.trim()}>
      <input type="radio" className="likert__input" name={name} checked={checked} onChange={onChange} />
      <span className="likert__station" aria-hidden="true" />
      <span className="likert__label">{label}</span>
    </label>
  )
}
