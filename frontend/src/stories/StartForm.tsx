import { useEffect, useRef, useState, type ChangeEvent, type SubmitEvent } from 'react'
import { ApiError, errorMessage } from '../api/client'
import ErrorAlert from '../ui/ErrorAlert'
import Icon from '../ui/Icon'
import { isPdf, MAX_PDF_BYTES, toBase64 } from './pdf'
import { useGenerate } from './queries'

type Missing = 'instruction' | 'context'

const MISSING: Record<Missing, string> = {
  instruction: 'Escribe la instrucción: qué historias le pides al PO.',
  context: 'Pega el documento de visión del producto o carga un archivo .md, .txt o .pdf.',
}

/** The instruction and the context document to generate the backlog; after an abandoned run, it starts with the same. */
export default function StartForm({ previous }: { previous?: { instruction: string; context: string } }) {
  const [instruction, setInstruction] = useState(previous?.instruction ?? '')
  const [context, setContext] = useState(previous?.context ?? '')
  const [file, setFile] = useState<string | null>(null)
  const [pdf, setPdf] = useState<{ name: string; content: string } | null>(null)
  const [missing, setMissing] = useState<Missing | null>(null)
  const [unreadable, setUnreadable] = useState<string | null>(null)
  const [tooLarge, setTooLarge] = useState<string | null>(null)
  const box = useRef<HTMLTextAreaElement>(null)
  const focusBox = useRef(false)
  const generate = useGenerate()
  const unreadablePdf =
    generate.error instanceof ApiError && generate.error.status === 422 && !!generate.variables && 'document' in generate.variables

  useEffect(() => {
    if (!pdf && focusBox.current) {
      focusBox.current = false
      box.current?.focus()
    }
  }, [pdf])

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    const gap = !instruction.trim() ? 'instruction' : !pdf && !context.trim() ? 'context' : null
    if (gap) {
      setMissing(gap)
      document.getElementById(`stories-${gap}`)?.focus()
      return
    }
    generate.mutate(
      pdf ? { instruction: instruction.trim(), document: pdf.content } : { instruction: instruction.trim(), context: context.trim() },
    )
  }

  async function load(event: ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0]
    event.target.value = ''
    if (!chosen) {
      return
    }
    generate.reset()
    setUnreadable(null)
    setTooLarge(null)
    if (isPdf(chosen) && chosen.size > MAX_PDF_BYTES) {
      setTooLarge(chosen.name)
      return
    }
    try {
      if (isPdf(chosen)) {
        setPdf({ name: chosen.name, content: await toBase64(chosen) })
        setContext('')
        setFile(null)
      } else {
        setContext(await chosen.text())
        setFile(chosen.name)
        setPdf(null)
      }
      setMissing(null)
    } catch {
      setUnreadable(chosen.name)
    }
  }

  function remove() {
    focusBox.current = true
    generate.reset()
    setPdf(null)
  }

  return (
    <form className="stories-start" onSubmit={submit} noValidate>
      <label className="field">
        <span className="field__label">Instrucción</span>
        <input
          id="stories-instruction"
          className="input"
          value={instruction}
          onChange={(event) => {
            setInstruction(event.target.value)
            setMissing(null)
          }}
          placeholder="Escribe las historias para que los profesores reserven salas"
          autoComplete="off"
          aria-invalid={missing === 'instruction' || undefined}
          aria-describedby={missing === 'instruction' ? 'stories-missing' : undefined}
        />
      </label>
      <div className="field">
        <div className="stories-start__context">
          <label className="field__label" id="stories-context-label" htmlFor="stories-context">
            Contexto: el documento de visión del producto
          </label>
          <label className="button button--secondary stories-start__file">
            <Icon name="file" />
            Cargar archivo
            <input
              className="visually-hidden"
              type="file"
              accept=".md,.txt,.pdf,text/markdown,text/plain,application/pdf"
              onChange={load}
            />
          </label>
        </div>
        {pdf ? (
          <div className="stories-start__pdf" role="group" aria-labelledby="stories-context-label">
            <Icon name="file" />
            <p className="stories-start__pdf-text">
              Se enviará <strong>{pdf.name}</strong> al agente.
            </p>
            <button type="button" className="button button--secondary" onClick={remove}>
              Quitar
            </button>
          </div>
        ) : (
          <>
            <textarea
              ref={box}
              id="stories-context"
              className="input stories-start__text"
              rows={9}
              value={context}
              onChange={(event) => {
                setContext(event.target.value)
                setMissing(null)
              }}
              placeholder="Pega aquí el documento: la visión, los usuarios, lo que debe hacer el producto y lo que queda fuera."
              aria-invalid={missing === 'context' || undefined}
              aria-describedby={missing === 'context' ? 'stories-missing' : undefined}
            />
            {file && <p className="stories-start__note">Cargado desde {file}. Puedes editarlo antes de generar.</p>}
          </>
        )}
      </div>
      {missing && (
        <p className="stories-start__missing" id="stories-missing">
          {MISSING[missing]}
        </p>
      )}
      {unreadable && <ErrorAlert>No se pudo leer {unreadable}. Prueba con un archivo .md, .txt o .pdf.</ErrorAlert>}
      {tooLarge && <ErrorAlert>{tooLarge} pesa más de 10 MB. Prueba con un PDF más liviano o pega el texto.</ErrorAlert>}
      {generate.isError &&
        (unreadablePdf && pdf ? (
          <ErrorAlert>
            No se pudo leer {pdf.name}: no tiene texto (puede ser escaneado). Prueba con el documento original o pega el texto.
          </ErrorAlert>
        ) : (
          <ErrorAlert>No se pudo empezar. {errorMessage(generate.error)}</ErrorAlert>
        ))}
      <div className="stories-start__foot">
        <button className="button" disabled={generate.isPending}>
          {generate.isPending ? 'Empezando…' : 'Generar el backlog'}
        </button>
      </div>
    </form>
  )
}
