import { useId, useRef, useState, type SubmitEvent } from 'react'
import { flushSync } from 'react-dom'
import { ApiError, errorMessage } from '../api/client'
import ErrorAlert from '../ui/ErrorAlert'
import LikertLine from './LikertLine'
import { missingOf, scaleOf, toSend, type Answers, type Question, type Questionnaire, type SurveyFlow, type Value } from './model'
import MultipleChoice from './MultipleChoice'
import OpenAnswer from './OpenAnswer'
import { useSendSurvey } from './queries'

type Props = {
  flow: SurveyFlow
  sessionId: string
  questionnaire: Questionnaire
  /** The session answered somewhere else while this form was open. */
  onConflict: () => void
}

/** The questions of a questionnaire and their sending: nothing is sent while a required one is missing. */
export default function SurveyForm({ flow, sessionId, questionnaire, onConflict }: Props) {
  const [answers, setAnswers] = useState<Answers>({})
  const [tried, setTried] = useState(false)
  const send = useSendSurvey(flow, sessionId)
  const form = useRef<HTMLFormElement>(null)
  const id = useId()
  const required = questionnaire.questions.filter((question) => question.required)
  const pending = missingOf(questionnaire, answers)
  const conflict = send.error instanceof ApiError && send.error.status === 409
  const anyNotApplicable = questionnaire.questions.some((question) => question.not_applicable)

  function answer(question: Question, value: Value) {
    setAnswers((current) => ({ ...current, [question.id]: value }))
  }

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.length === 0) {
      send.mutate(toSend(questionnaire, answers), {
        onError: (error) => {
          if (error instanceof ApiError && error.status === 409) {
            onConflict()
          }
        },
      })
      return
    }
    // Draw the messages first, so the scroll below accounts for their height.
    flushSync(() => setTried(true))
    const block = form.current?.querySelector<HTMLElement>(`[data-question="${pending[0].id}"]`)
    // Show the whole question with its message, not just the control that takes the focus.
    block?.scrollIntoView({ block: 'nearest' })
    block?.querySelector<HTMLElement>('input, textarea')?.focus({ preventScroll: true })
  }

  return (
    <form ref={form} className="survey__form" onSubmit={submit} noValidate>
      <div className="survey__body" inert={send.isPending}>
        {questionnaire.questions.map((question) => {
          const name = `${id}-${question.id}`
          const value = answers[question.id]
          const missing = tried && pending.includes(question)
          switch (question.type) {
            case 'likert':
              return (
                <LikertLine
                  key={question.id}
                  id={question.id}
                  name={name}
                  statement={question.text}
                  labels={scaleOf(question, questionnaire.scale)}
                  start={question.scale_start}
                  notApplicable={question.not_applicable}
                  reserve={anyNotApplicable}
                  value={value}
                  missing={missing}
                  onChange={(point) => answer(question, point)}
                />
              )
            case 'multiple':
              return (
                <MultipleChoice
                  key={question.id}
                  name={name}
                  question={question}
                  value={Array.isArray(value) ? value : []}
                  missing={missing}
                  onChange={(marked) => answer(question, marked)}
                />
              )
            case 'open':
              return (
                <OpenAnswer
                  key={question.id}
                  name={name}
                  question={question}
                  value={typeof value === 'string' ? value : ''}
                  missing={missing}
                  onChange={(text) => answer(question, text)}
                />
              )
          }
        })}
      </div>
      {send.isError && !conflict && (
        <div className="survey__error">
          <ErrorAlert>
            No se pudo guardar la encuesta. Tus respuestas siguen aquí: envíalas de nuevo.{'\n'}
            {errorMessage(send.error)}
          </ErrorAlert>
        </div>
      )}
      <div className="survey__foot">
        <span className={`survey__count ${tried && pending.length ? 'survey__count--missing' : ''}`.trim()} aria-live="polite">
          {tried && pending.length
            ? pending.length === 1
              ? 'Falta 1 respuesta'
              : `Faltan ${pending.length} respuestas`
            : `${required.length - pending.length} de ${required.length} respondidas`}
        </span>
        <button className="button" disabled={send.isPending}>
          {send.isPending ? 'Enviando…' : 'Enviar respuestas'}
        </button>
      </div>
    </form>
  )
}
