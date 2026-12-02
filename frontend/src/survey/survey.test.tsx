import { fireEvent, render, screen, within } from '@testing-library/react'
import { beforeAll, expect, test } from 'vitest'
import SurveyPage from './SurveyPage'

// jsdom has no modal dialogs (opening and closing only toggle the open attribute) and does not scroll.
beforeAll(() => {
  Element.prototype.scrollIntoView = () => {}
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    this.removeAttribute('open')
  }
})

function answer(statement: string, option: string) {
  const line = screen.getByRole('radiogroup', { name: statement })
  fireEvent.click(within(line).getByRole('radio', { name: option }))
}

function answerAll() {
  answer('La sesión fue buena', 'De acuerdo')
  answer('El agente me fue útil', 'Muy de acuerdo')
  answer('Confío en el trabajo del agente', 'En desacuerdo')
}

test('the survey opens by itself and describes the session it asks about', () => {
  render(<SurveyPage />)

  const dialog = screen.getByRole('dialog', { name: '¿Qué tal fue la sesión?' })
  const description = document.getElementById(dialog.getAttribute('aria-describedby') ?? '')
  expect(description?.textContent).toContain('SCRUM-18')
  expect(description?.textContent).toContain('Terminado')
  expect(description?.textContent).toContain('Datos de ejemplo')
  expect(within(dialog).getAllByRole('radio')).toHaveLength(15)
  expect(document.activeElement).toBe(within(dialog).getByRole('heading', { name: '¿Qué tal fue la sesión?' }))
})

test('the answers are only sent once the three statements are answered', () => {
  render(<SurveyPage />)
  answer('La sesión fue buena', 'De acuerdo')
  answer('El agente me fue útil', 'Muy de acuerdo')
  expect(screen.getByText('2 de 3 respondidas')).toBeTruthy()

  fireEvent.click(screen.getByRole('button', { name: 'Enviar respuestas' }))

  expect(screen.queryByRole('heading', { name: 'Gracias por responder' })).toBeNull()
  const missing = screen.getByRole('radiogroup', { name: 'Confío en el trabajo del agente' })
  expect(missing.getAttribute('aria-invalid')).toBe('true')
  expect(within(missing).getByText('Elige una opción.')).toBeTruthy()
  expect(screen.getByText('Falta «Confío en el trabajo del agente»')).toBeTruthy()
  expect(document.activeElement).toBe(within(missing).getByRole('radio', { name: 'Muy en desacuerdo' }))
  expect(screen.getAllByText('Elige una opción.')).toHaveLength(1)

  answer('Confío en el trabajo del agente', 'Ni de acuerdo ni en desacuerdo')
  expect(screen.getByText('3 de 3 respondidas')).toBeTruthy()
  expect(screen.queryByText('Elige una opción.')).toBeNull()
})

test('sending thanks the person and shows the answers, which can be given again', () => {
  render(<SurveyPage />)
  answerAll()

  fireEvent.click(screen.getByRole('button', { name: 'Enviar respuestas' }))

  expect(screen.getByRole('heading', { name: 'Gracias por responder' })).toBeTruthy()
  const rows = screen.getAllByRole('term').map((term) => [term.textContent, term.nextElementSibling?.textContent])
  expect(rows).toEqual([
    ['La sesión fue buena', 'De acuerdo'],
    ['El agente me fue útil', 'Muy de acuerdo'],
    ['Confío en el trabajo del agente', 'En desacuerdo'],
  ])

  fireEvent.click(screen.getByRole('button', { name: 'Responder de nuevo' }))
  expect(screen.getByText('0 de 3 respondidas')).toBeTruthy()
  expect(document.activeElement).toBe(screen.getByRole('heading', { name: '¿Qué tal fue la sesión?' }))
})

test('escape does not close the survey before it is sent', () => {
  render(<SurveyPage />)
  const dialog = screen.getByRole('dialog')

  const escape = new Event('cancel', { cancelable: true })
  fireEvent(dialog, escape)

  expect(escape.defaultPrevented).toBe(true)
  expect(screen.getByRole('dialog')).toBeTruthy()
})

test('closing after sending returns to the page, which can open the survey again', () => {
  render(<SurveyPage />)
  answerAll()
  fireEvent.click(screen.getByRole('button', { name: 'Enviar respuestas' }))

  fireEvent.click(screen.getByRole('button', { name: 'Cerrar' }))
  expect(screen.queryByRole('dialog')).toBeNull()
  const open = screen.getByRole('button', { name: 'Abrir la encuesta' })
  expect(document.activeElement).toBe(open)

  fireEvent.click(open)
  expect(screen.getByText('0 de 3 respondidas')).toBeTruthy()
})
