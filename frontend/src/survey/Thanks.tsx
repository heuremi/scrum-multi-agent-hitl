import type { CSSProperties } from 'react'
import { NOT_APPLICABLE, scaleOf, type Answered, type SavedAnswer } from './model'

type Props = {
  saved: Answered
  onClose: () => void
}

/** What the session answered, as the API saved it. */
export default function Thanks({ saved, onClose }: Props) {
  return (
    <>
      <div className="survey__body survey__thanks">
        <p className="survey__note">Tus respuestas quedaron guardadas.</p>
        <dl className="survey__answers">
          {saved.answers.map((answer, index) => (
            <div
              key={answer.id}
              className={`survey__answer ${answer.type === 'likert' ? '' : 'survey__answer--below'}`.trim()}
              style={{ '--i': index } as CSSProperties}
            >
              <dt>{answer.text}</dt>
              <Given answer={answer} general={saved.scale} />
            </div>
          ))}
        </dl>
      </div>
      <div className="survey__foot survey__foot--end">
        <button type="button" className="button" onClick={onClose}>
          Cerrar
        </button>
      </div>
    </>
  )
}

function Given({ answer, general }: { answer: SavedAnswer; general: string[] }) {
  const given = answer.answer
  if (Array.isArray(given)) {
    return (
      <dd>
        <ul className="survey__marked">
          {answer.options
            .filter((option) => given.includes(option.id))
            .map((option) => (
              <li key={option.id}>{option.text}</li>
            ))}
        </ul>
      </dd>
    )
  }
  if (typeof given === 'number') {
    const labels = scaleOf(answer, general)
    const point = given - answer.scale_start
    return (
      <dd>
        {labels[point]}
        {/* Where the answer sits on the scale, at a glance and not clickable. */}
        <span className="survey__mini" aria-hidden="true">
          {labels.map((label, stop) => (
            <span key={label} className={`survey__dot ${stop === point ? 'survey__dot--chosen' : ''}`.trim()} />
          ))}
        </span>
      </dd>
    )
  }
  if (given === NOT_APPLICABLE) {
    return <dd>No aplica</dd>
  }
  return given ? <dd className="survey__written">{given}</dd> : <dd className="survey__none">Sin respuesta</dd>
}
