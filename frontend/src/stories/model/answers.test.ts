import { describe, expect, test } from 'vitest'
import { answerOf, answerText, dontKnow, emptyChoice, pick, problemOf, write } from './answers'
import type { Question } from './backlog'

const single: Question = {
  header: 'Anticipación',
  question: '¿Con cuánta anticipación se debe hacer una reserva?',
  options: [
    { label: '24 horas', description: 'Un día hábil antes.' },
    { label: '48 horas', description: 'Dos días antes.' },
  ],
  multi_select: false,
}
const several: Question = {
  header: 'Salas esp.',
  question: '¿Qué salas necesitan aprobación?',
  options: [
    { label: 'Laboratorios', description: 'Los laboratorios de computación.' },
    { label: 'Auditorio', description: 'El auditorio de la facultad.' },
    { label: 'Ninguna', description: 'Todas se confirman al reservar.' },
  ],
  multi_select: true,
}
const open: Question = { header: 'Semestre', question: '¿Cuándo termina el semestre?', options: [], multi_select: false }

describe('a question with one answer', () => {
  test('an option replaces the other answer, and writing replaces the option', () => {
    const written = { ...write(single, emptyChoice(single)), other: 'Una semana' }
    const picked = pick(single, written, '48 horas')
    expect(answerOf(picked)).toEqual({ selected: ['48 horas'], other: '', unknown: false })
    expect(answerOf(write(single, picked))).toEqual({ selected: [], other: 'Una semana', unknown: false })
  })

  test('"No sé" clears what was chosen', () => {
    expect(answerOf(dontKnow(pick(single, emptyChoice(single), '24 horas')))).toEqual({
      selected: [],
      other: '',
      unknown: true,
    })
  })
})

describe('a question with several answers', () => {
  test('options toggle and keep the order of the question; another answer joins them', () => {
    let choice = pick(several, emptyChoice(several), 'Auditorio')
    choice = pick(several, choice, 'Laboratorios')
    choice = { ...write(several, choice), other: 'La sala de consejo' }
    const answer = answerOf(choice)
    expect(answer).toEqual({ selected: ['Laboratorios', 'Auditorio'], other: 'La sala de consejo', unknown: false })
    expect(answerText(answer)).toBe('Laboratorios, Auditorio, La sala de consejo')
    expect(answerOf(pick(several, choice, 'Auditorio')).selected).toEqual(['Laboratorios'])
  })

  test('unmarking the other answer leaves its text out', () => {
    const choice = write(several, { ...write(several, emptyChoice(several)), other: 'Otra' }, false)
    expect(answerOf(pick(several, choice, 'Ninguna'))).toEqual({ selected: ['Ninguna'], other: '', unknown: false })
  })
})

describe('problemOf', () => {
  test('asks for an answer until there is one', () => {
    expect(problemOf(emptyChoice(single))).toBe('Elige una opción, escribe otra respuesta o marca «No sé».')
    expect(problemOf(emptyChoice(open))).toBe('Escribe tu respuesta.')
    expect(problemOf({ ...emptyChoice(open), other: '  ' })).toBe('Escribe tu respuesta.')
    expect(problemOf(write(several, pick(several, emptyChoice(several), 'Auditorio')))).toBe(
      'Escribe la otra respuesta o desmárcala.',
    )
  })

  test('accepts an option, a written answer or "No sé"', () => {
    expect(problemOf(pick(single, emptyChoice(single), '24 horas'))).toBeNull()
    expect(problemOf({ ...emptyChoice(open), other: 'En julio' })).toBeNull()
    expect(problemOf(dontKnow(emptyChoice(open)))).toBeNull()
    expect(answerText(answerOf(dontKnow(emptyChoice(open))))).toBe('No sé')
  })
})
