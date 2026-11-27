import { useState, type SubmitEvent } from 'react'
import { errorMessage } from '../api/client'
import Icon from '../ui/Icon'
import type { Planning } from './model/planning'
import { useStartPlanning } from './queries'

/** Capacity and weeks to start a planning; after one, it starts with the previous values. */
export default function StartForm({ previous }: { previous?: Planning }) {
  const [capacity, setCapacity] = useState(previous ? String(previous.capacity) : '')
  const [weeks, setWeeks] = useState(previous ? String(previous.weeks) : '')
  const [invalid, setInvalid] = useState<'capacity' | 'weeks' | null>(null)
  const start = useStartPlanning()

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    const points = Number(capacity)
    const length = Number(weeks)
    if (!Number.isInteger(points) || points < 1) {
      setInvalid('capacity')
      document.getElementById('planning-capacity')?.focus()
      return
    }
    if (!Number.isInteger(length) || length < 1) {
      setInvalid('weeks')
      document.getElementById('planning-weeks')?.focus()
      return
    }
    start.mutate({ capacity: points, weeks: length })
  }

  return (
    <form className="planning-start" onSubmit={submit} noValidate>
      <label className="field">
        <span className="field__label">Capacidad (puntos)</span>
        <input
          id="planning-capacity"
          className="input input--number"
          inputMode="numeric"
          value={capacity}
          onChange={(event) => {
            setCapacity(event.target.value)
            setInvalid(null)
          }}
          placeholder="20"
          autoComplete="off"
          aria-invalid={invalid === 'capacity' || undefined}
          aria-describedby={invalid === 'capacity' ? 'planning-invalid' : undefined}
        />
      </label>
      <label className="field">
        <span className="field__label">Duración (semanas)</span>
        <input
          id="planning-weeks"
          className="input input--number"
          inputMode="numeric"
          value={weeks}
          onChange={(event) => {
            setWeeks(event.target.value)
            setInvalid(null)
          }}
          placeholder="2"
          autoComplete="off"
          aria-invalid={invalid === 'weeks' || undefined}
          aria-describedby={invalid === 'weeks' ? 'planning-invalid' : undefined}
        />
      </label>
      <button className="button" disabled={start.isPending}>
        {start.isPending ? 'Empezando…' : previous ? 'Empezar planning' : 'Empezar el planning'}
      </button>
      {invalid && (
        <p className="planning-start__invalid" id="planning-invalid">
          {invalid === 'capacity'
            ? 'La capacidad es la cantidad de story points del sprint: un número entero mayor que 0.'
            : 'La duración es la cantidad de semanas del sprint: un número entero mayor que 0.'}
        </p>
      )}
      {start.isError && (
        <div className="alert planning-start__error" role="alert">
          <Icon name="alert" />
          <p className="alert__text">No se pudo empezar. {errorMessage(start.error)}</p>
        </div>
      )}
    </form>
  )
}
