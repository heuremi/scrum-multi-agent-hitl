import { useState, type KeyboardEvent, type SubmitEvent } from 'react'
import { errorMessage } from '../api/client'
import ErrorAlert from '../ui/ErrorAlert'
import { modKey } from '../ui/modKey'
import { useAddStory } from './queries'

/** After the kickoff: ask the PO for one story the backlog does not have; it is reviewed like the others. */
export default function AddStoryForm() {
  const [request, setRequest] = useState('')
  const [missing, setMissing] = useState(false)
  const add = useAddStory()

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (add.isPending) {
      return
    }
    if (!request.trim()) {
      setMissing(true)
      document.getElementById('stories-request')?.focus()
      return
    }
    add.mutate(request.trim())
  }

  function sendWithKeys(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      event.currentTarget.form?.requestSubmit()
    }
  }

  return (
    <section className="card stories-add" aria-labelledby="stories-add-title">
      <div>
        <h2 className="card__title" id="stories-add-title">
          Pedir una historia nueva
        </h2>
        <p className="muted">
          El PO la escribe a partir de tu pedido, te pregunta lo que falte y te la muestra para que la revises; si la
          apruebas, la publica en Jira.
        </p>
      </div>
      <form className="stories-add__form" onSubmit={submit} noValidate>
        <label className="field">
          <span className="field__label">Qué historia necesitas</span>
          <textarea
            id="stories-request"
            className="input stories-add__text"
            rows={3}
            value={request}
            disabled={add.isPending}
            onChange={(event) => {
              setRequest(event.target.value)
              setMissing(false)
            }}
            onKeyDown={sendWithKeys}
            placeholder="Los profesores necesitan cancelar una reserva hasta una hora antes"
            aria-invalid={missing || undefined}
            aria-describedby={missing ? 'stories-request-missing' : undefined}
          />
        </label>
        {missing && (
          <p className="stories-start__missing" id="stories-request-missing">
            Escribe qué historia necesitas.
          </p>
        )}
        {add.isError && <ErrorAlert>No se pudo pedir la historia. {errorMessage(add.error)}</ErrorAlert>}
        <div className="stories-add__foot">
          <span className="foot__hint foot__hint--keys">{modKey()} + Enter para pedirla</span>
          <button className="button" disabled={add.isPending}>
            {add.isPending ? 'Pidiendo…' : 'Pedir la historia'}
          </button>
        </div>
      </form>
    </section>
  )
}
