import type { components } from '../api/schema'
import type { Tone } from '../ui/StatusBadge'

export type SurveyFlow = components['schemas']['SurveyFlow']
export type Questionnaire = components['schemas']['QuestionnaireResponse']
export type Question = components['schemas']['SurveyQuestionResponse']
export type Answered = components['schemas']['AnsweredSurveyResponse']
export type SavedAnswer = components['schemas']['SurveyAnswerResponse']

/** The answer of a Likert question that does not apply to the session. */
export const NOT_APPLICABLE = 'not_applicable'

export const MAX_OPEN_ANSWER = 2000

/** A point of the scale or "not_applicable", the marked option ids, or a text. */
export type Value = number | string | string[]

/** What the person has answered so far, by question id. */
export type Answers = Record<string, Value | undefined>

/** The session the survey asks about, in words, and how it ended. */
export type SurveySession = {
  flow: string
  key?: string
  outcome?: { tone: Tone; label: string; note?: string | null }
}

export function isAnswered(question: Question, value: Value | undefined): boolean {
  if (question.type === 'multiple') {
    return Array.isArray(value) && value.length > 0
  }
  if (question.type === 'open') {
    return typeof value === 'string' && value.trim() !== ''
  }
  return typeof value === 'number' || value === NOT_APPLICABLE
}

/** The required questions still without an answer, in order. */
export function missingOf(questionnaire: Questionnaire, answers: Answers): Question[] {
  return questionnaire.questions.filter((question) => question.required && !isAnswered(question, answers[question.id]))
}

/** The answers as the API takes them: one value per answered question, texts trimmed. */
export function toSend(questionnaire: Questionnaire, answers: Answers): Record<string, Value> {
  const sent: Record<string, Value> = {}
  for (const question of questionnaire.questions) {
    const value = answers[question.id]
    if (value !== undefined && isAnswered(question, value)) {
      sent[question.id] = typeof value === 'string' ? value.trim() : value
    }
  }
  return sent
}

/** The labels a Likert question is answered on: its own or the questionnaire's. */
export function scaleOf(question: { scale: string[] | null }, general: string[]): string[] {
  return question.scale ?? general
}
