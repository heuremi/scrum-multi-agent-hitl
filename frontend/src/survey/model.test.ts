import { expect, test } from 'vitest'
import { isAnswered, missingOf, NOT_APPLICABLE, progressOf, sectionsOf, toSend, type Answers } from './model'
import { QUESTIONNAIRE } from './survey.fixture'

const [i1, i14, change, b1, b4] = QUESTIONNAIRE.questions

test('a question counts as answered once it has a point, a mark or some text', () => {
  expect(isAnswered(i1, undefined)).toBe(false)
  expect(isAnswered(i1, 3)).toBe(true)
  expect(isAnswered(i14, NOT_APPLICABLE)).toBe(true)
  expect(isAnswered(b4, 0)).toBe(true)
  expect(isAnswered(b1, [])).toBe(false)
  expect(isAnswered(b1, ['team'])).toBe(true)
  expect(isAnswered(change, '   ')).toBe(false)
  expect(isAnswered(change, 'Menos historias')).toBe(true)
})

test('only the required questions without an answer are missing', () => {
  const answers: Answers = { i1: 5, b1: [] }

  expect(missingOf(QUESTIONNAIRE, answers).map((question) => question.id)).toEqual(['i14', 'b1', 'b4'])
  expect(missingOf(QUESTIONNAIRE, { i1: 5, i14: NOT_APPLICABLE, b1: ['none'], b4: 0 })).toEqual([])
})

test('what is sent leaves out the empty texts and trims the others', () => {
  const answers: Answers = { i1: 5, i14: NOT_APPLICABLE, change: '  ', b1: ['team', 'knowledge'], b4: 0 }

  expect(toSend(QUESTIONNAIRE, answers)).toEqual({ i1: 5, i14: 'not_applicable', b1: ['team', 'knowledge'], b4: 0 })
  expect(toSend(QUESTIONNAIRE, { ...answers, change: ' Menos historias ' }).change).toBe('Menos historias')
})

test('the questions are grouped while their section stays the same', () => {
  const sections = sectionsOf(QUESTIONNAIRE)

  expect(sections.map((section) => [section.title, section.questions.map((question) => question.id)])).toEqual([
    ['Historias propuestas', ['i1']],
    ['Preguntas y refinamiento', ['i14', 'change']],
    ['Bitácora', ['b1', 'b4']],
  ])
  const untitled = { ...QUESTIONNAIRE, questions: QUESTIONNAIRE.questions.map((question) => ({ ...question, section: null })) }
  expect(sectionsOf(untitled).map((section) => section.title)).toEqual([null])
})

test('the progress of a section counts only its required questions', () => {
  const [, asked, log] = sectionsOf(QUESTIONNAIRE)

  expect(progressOf(asked, {})).toEqual({ answered: 0, required: 1 })
  expect(progressOf(asked, { i14: NOT_APPLICABLE, change: 'Menos historias' })).toEqual({ answered: 1, required: 1 })
  expect(progressOf(log, { b1: ['team'] })).toEqual({ answered: 1, required: 2 })
})
