import { describe, expect, test } from 'vitest'
import { promptOf } from './question'
import { QUESTIONS } from './questions.fixture'

const GOAL =
  'Que los profesores de la Facultad de Ingeniería reserven por sí mismos una sala disponible, sin dobles reservas ni esperar a la secretaría.'

describe('promptOf', () => {
  test('reads the proposed Product Goal without the reply line', () => {
    expect(promptOf(QUESTIONS.goal)).toEqual({ kind: 'goal', goal: GOAL, last: false })
  })

  test('knows the last proposal, where the reply becomes the Product Goal', () => {
    expect(promptOf(QUESTIONS.goalLast)).toEqual({ kind: 'goal', goal: GOAL, last: true })
  })

  test('reads the story in review with its place and what is pending with the client', () => {
    expect(promptOf(QUESTIONS.review)).toEqual({
      kind: 'review',
      position: 3,
      total: 6,
      story: {
        id: 'US-3',
        asA: 'profesor',
        iWant: 'cancelar mis propias reservas',
        soThat: 'liberar la sala cuando ya no la necesito',
        criteria: [
          'Dado que tengo una reserva futura, cuando la cancelo, entonces la sala queda disponible en ese horario.',
          'Dado que cancelé una reserva, cuando reviso mis reservas, entonces ya no aparece.',
          'Dado que una reserva es de otro profesor, cuando intento cancelarla, entonces no se me permite.',
        ],
        source: 'El profesor puede ver y cancelar sus propias reservas.',
        pending: ['¿Hasta cuántas horas antes del inicio se puede cancelar una reserva?'],
      },
    })
  })

  test('keeps a source of several lines and an empty pending list', () => {
    const prompt = promptOf(QUESTIONS.reviewWithoutPending)
    expect(prompt?.kind === 'review' && prompt.story.source).toBe(
      'El profesor consulta la disponibilidad de las salas por fecha y horario.\nQue un profesor pueda saber en el momento si una sala está disponible.',
    )
    expect(prompt?.kind === 'review' && prompt.story.pending).toEqual([])
    expect(prompt?.kind === 'review' && prompt.position).toBe(1)
  })

  test('has nothing to read in the questions with options, a missing question or an unknown one', () => {
    expect(promptOf(QUESTIONS.asks)).toBeNull()
    expect(promptOf(null)).toBeNull()
    expect(promptOf('')).toBeNull()
    expect(promptOf('Story 3 of 6\n\n[US-3]\nsomething the screen does not know')).toBeNull()
  })
})
