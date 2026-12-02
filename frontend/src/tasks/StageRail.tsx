import { STAGES, isOpen, stageIndex, toneOf, type Development } from './status'

/** The stages of a development on a rail: green up to the current one, pending after it. */
export default function StageRail({ development }: { development: Development }) {
  const stage = stageIndex(development)
  // a closed development without a stage was recorded before stages existed: it has nothing ahead
  const unrecorded = stage < 0 && !isOpen(development)

  return (
    <section className="stage-rail" aria-labelledby="stage-rail-title">
      <h3 className="stage-rail__title" id="stage-rail-title">
        Etapa
      </h3>
      {unrecorded ? (
        <p className="stage-rail__note">Este desarrollo no registró su etapa.</p>
      ) : (
        <Stops stage={stage} completed={toneOf(development) === 'completed'} />
      )}
      {stage < 0 && !unrecorded && <p className="stage-rail__note">Todavía no empieza la primera etapa.</p>}
      {/* announces the change of stage while the Developer works; the heading's sign announces the status */}
      <span className="visually-hidden" role="status">
        {stage >= 0 ? `Etapa: ${STAGES[stage].label}` : ''}
      </span>
    </section>
  )
}

function Stops({ stage, completed }: { stage: number; completed: boolean }) {
  return (
    <ol className="stage-rail__stops">
      {STAGES.map((item, index) => {
        const place = index < stage || (completed && index === stage) ? 'passed' : index === stage ? 'here' : 'ahead'
        return (
          <li key={item.id} className={`stage-rail__stop is-${place}`} aria-current={place === 'here' ? 'step' : undefined}>
            <span className="stage-rail__dot" aria-hidden="true" />
            <span className="stage-rail__name">
              {item.label}
              {place !== 'here' && <span className="visually-hidden">{place === 'passed' ? ', hecha' : ', por venir'}</span>}
            </span>
          </li>
        )
      })}
    </ol>
  )
}
