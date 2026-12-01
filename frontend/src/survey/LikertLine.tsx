import { SCALE } from './likert'

type Props = {
  name: string
  statement: string
  value: number | undefined
  /** Shows that the statement still needs an answer. */
  missing?: boolean
  onChange: (value: number) => void
}

/** One statement and its scale, drawn as a line of stations over native radio buttons. */
export default function LikertLine({ name, statement, value, missing = false, onChange }: Props) {
  return (
    <fieldset
      className={`likert ${missing ? 'likert--missing' : ''}`.trim()}
      role="radiogroup"
      aria-required="true"
      aria-invalid={missing || undefined}
      aria-describedby={missing ? `${name}-missing` : undefined}
    >
      <legend className="likert__statement">{statement}</legend>
      {missing && (
        <p className="likert__missing" id={`${name}-missing`}>
          Elige una opción.
        </p>
      )}
      <div className="likert__line">
        {SCALE.map((label, index) => {
          const point = index + 1
          return (
            <label key={point} className="likert__stop">
              <input
                type="radio"
                className="likert__input"
                name={name}
                value={point}
                checked={value === point}
                onChange={() => onChange(point)}
              />
              <span className="likert__station" aria-hidden="true" />
              <span className="likert__label">{label}</span>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
