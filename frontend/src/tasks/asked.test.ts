import { expect, test } from 'vitest'
import { askedPairs } from './asked'

test('each question comes with its answer, in order', () => {
  expect(askedPairs('Q: Which language?\nA: Python\n\nQ: Which names?\nA: No sé')).toEqual([
    { question: 'Which language?', answer: 'Python' },
    { question: 'Which names?', answer: 'No sé' },
  ])
})

test('an answer written on several lines stays whole', () => {
  expect(askedPairs('Q: Notes?\nA: first line\nsecond line')).toEqual([
    { question: 'Notes?', answer: 'first line\nsecond line' },
  ])
})

test('an answer given as text is not read as questions', () => {
  expect(askedPairs('yes')).toBeNull()
})
