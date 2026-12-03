import type { Answered, Question, Questionnaire } from './model'

const likert = (id: string, text: string, changes: Partial<Question> = {}): Question => ({
  id,
  type: 'likert',
  text,
  required: true,
  not_applicable: false,
  scale: null,
  scale_start: 1,
  options: [],
  section: null,
  ...changes,
})

/** A questionnaire with one question of each kind the API can ask, in three sections. */
export const QUESTIONNAIRE: Questionnaire = {
  flow: 'user_stories',
  instruction: 'Responde pensando en lo que propuso el PO-IA.',
  scale: ['Muy en desacuerdo', 'En desacuerdo', 'Ni de acuerdo ni en desacuerdo', 'De acuerdo', 'Muy de acuerdo'],
  questions: [
    likert('i1', 'Las historias eran fáciles de entender.', { section: 'Historias propuestas' }),
    likert('i14', 'Las preguntas del PO-IA eran claras.', { not_applicable: true, section: 'Preguntas y refinamiento' }),
    {
      ...likert('change', '¿Qué cambiarías de lo que propuso el PO-IA?', { section: 'Preguntas y refinamiento' }),
      type: 'open',
      required: false,
    },
    {
      ...likert('b1', '¿Cómo verificaste lo que propuso el PO-IA?', { section: 'Bitácora' }),
      type: 'multiple',
      options: [
        { id: 'knowledge', text: 'Lo comparé con lo que sé del producto' },
        { id: 'team', text: 'Lo consulté con mi equipo' },
        { id: 'none', text: 'No lo verifiqué' },
      ],
    },
    likert('b4', '¿Cuánto usaste otras herramientas de IA?', {
      scale: ['No las usé', 'No me sirvieron nada', 'Me sirvieron poco', 'Me sirvieron bastante', 'Me sirvieron mucho'],
      scale_start: 0,
      section: 'Bitácora',
    }),
  ],
}

/** The response the API returns once that questionnaire is saved. */
export const ANSWERED: Answered = {
  moment: 'end',
  scale: QUESTIONNAIRE.scale,
  at: '2026-12-03T15:00:00Z',
  answers: [
    { id: 'i1', type: 'likert', text: 'Las historias eran fáciles de entender.', answer: 4, scale: null, scale_start: 1, options: [] },
    { id: 'i14', type: 'likert', text: 'Las preguntas del PO-IA eran claras.', answer: 'not_applicable', scale: null, scale_start: 1, options: [] },
    { id: 'change', type: 'open', text: '¿Qué cambiarías de lo que propuso el PO-IA?', answer: null, scale: null, scale_start: 1, options: [] },
    {
      id: 'b1',
      type: 'multiple',
      text: '¿Cómo verificaste lo que propuso el PO-IA?',
      answer: ['knowledge', 'team'],
      scale: null,
      scale_start: 1,
      options: QUESTIONNAIRE.questions[3].options,
    },
    {
      id: 'b4',
      type: 'likert',
      text: '¿Cuánto usaste otras herramientas de IA?',
      answer: 0,
      scale: QUESTIONNAIRE.questions[4].scale,
      scale_start: 0,
      options: [],
    },
  ],
}
