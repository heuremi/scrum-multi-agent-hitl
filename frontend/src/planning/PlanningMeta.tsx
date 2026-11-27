import type { Planning } from './model/planning'
import { formatNumber } from './model/sprint'

/** Capacity, duration and the machine that drives the planning, in one line. */
export default function PlanningMeta({ planning }: { planning: Planning }) {
  return (
    <dl className="planning-meta">
      <div>
        <dt>Capacidad</dt>
        <dd>{formatNumber(planning.capacity)} puntos</dd>
      </div>
      <div>
        <dt>Duración</dt>
        <dd>
          {planning.weeks} {planning.weeks === 1 ? 'semana' : 'semanas'}
        </dd>
      </div>
      <div>
        <dt>Conducido desde</dt>
        <dd>{planning.mine ? 'esta máquina' : 'otra máquina'}</dd>
      </div>
    </dl>
  )
}
