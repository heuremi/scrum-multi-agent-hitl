import { describe, expect, test } from 'vitest'
import { developerAsksText, positionOf, proposalOf } from './question'
import { QUESTIONS } from './questions.fixture'

describe('positionOf', () => {
  test('knows the step of each question the backend asks', () => {
    expect(positionOf(QUESTIONS.goal)).toEqual({ step: 'goal' })
    expect(positionOf(QUESTIONS.candidates)).toEqual({ step: 'candidates' })
    expect(positionOf(QUESTIONS.selection)).toEqual({ step: 'estimate' })
    expect(positionOf(QUESTIONS.tasks)).toEqual({ step: 'tasks', story: { key: 'SCRUM-12', position: 1, total: 3 } })
    expect(positionOf(QUESTIONS.tasksSecondStory)).toEqual({
      step: 'tasks',
      story: { key: 'SCRUM-14', position: 2, total: 3 },
    })
  })

  test('places the pauses of the Developer for its questions at their step and story', () => {
    expect(positionOf(QUESTIONS.developerAsksEstimate)).toEqual({ step: 'estimate' })
    expect(positionOf(QUESTIONS.developerAsksTasks)).toEqual({
      step: 'tasks',
      story: { key: 'SCRUM-14', position: 2, total: 3 },
    })
  })

  test('reads the story of a pause whose title has parentheses', () => {
    const question = QUESTIONS.developerAsksTasks.replace('Inicio de sesión', 'Login (OAuth) (beta)')
    expect(positionOf(question)).toEqual({ step: 'tasks', story: { key: 'SCRUM-14', position: 2, total: 3 } })
  })

  test('has no step for a missing question or one it does not know', () => {
    expect(positionOf(null)).toBeNull()
    expect(positionOf('')).toBeNull()
    expect(positionOf('The Developer needs the repository URL before it can go on.')).toBeNull()
  })
})

describe('proposalOf', () => {
  test('reads the goal without the review line', () => {
    expect(proposalOf(QUESTIONS.goal)).toEqual({
      kind: 'goal',
      goal: 'Que una persona pueda crear su cuenta, iniciar sesión y recuperar su contraseña con su correo.',
    })
  })

  test('reads the candidate stories in order, with the goal they reach', () => {
    expect(proposalOf(QUESTIONS.candidates)).toEqual({
      kind: 'candidates',
      goal: 'Que una persona pueda crear su cuenta, iniciar sesión y recuperar su contraseña con su correo.',
      stories: [
        { key: 'SCRUM-12', title: 'Registro con correo' },
        { key: 'SCRUM-14', title: 'Inicio de sesión' },
        { key: 'SCRUM-15', title: 'Recuperar contraseña' },
        { key: 'SCRUM-16', title: 'Login: Google y GitHub' },
        { key: 'SCRUM-18', title: 'Panel de administración' },
      ],
    })
  })

  test('reads the estimate: stories in and out of the sprint, their points, what changed and the notes', () => {
    expect(proposalOf(QUESTIONS.selection)).toEqual({
      kind: 'estimate',
      inSprint: [
        { key: 'SCRUM-12', title: 'Registro con correo', points: 5, change: 'estimada ahora' },
        { key: 'SCRUM-14', title: 'Inicio de sesión', points: 3, change: null },
        { key: 'SCRUM-16', title: 'Login: Google y GitHub', points: 2.5, change: 'antes 2' },
      ],
      inBacklog: [
        { key: 'SCRUM-15', title: 'Recuperar contraseña', points: 8, change: 'antes 5' },
        { key: 'SCRUM-18', title: 'Panel de administración', points: 13, change: null },
      ],
      points: 10.5,
      capacity: 20,
      notes: 'SCRUM-15 grows to 8 points: the reset link needs its own expiry.',
    })
  })

  test('reads an estimate with every story in the sprint and no notes', () => {
    const proposal = proposalOf(QUESTIONS.selectionWithoutBacklogOrNotes)
    expect(proposal).toMatchObject({ kind: 'estimate', inBacklog: [], points: 31.5, capacity: 20, notes: '' })
    expect(proposal?.kind === 'estimate' && proposal.inSprint.map((story) => story.key)).toEqual([
      'SCRUM-12',
      'SCRUM-14',
      'SCRUM-15',
      'SCRUM-16',
      'SCRUM-18',
    ])
  })

  test('reads the tasks of a story with their hours, description, criteria and total', () => {
    expect(proposalOf(QUESTIONS.tasks)).toEqual({
      kind: 'tasks',
      story: { key: 'SCRUM-12', title: 'Registro con correo', points: 5, position: 1, total: 3 },
      tasks: [
        {
          summary: 'Create the users table and its migration',
          hours: 3,
          description: 'Email is unique; the password is stored as a hash.',
          criteria: ['The migration runs up and down without errors'],
        },
        {
          summary: 'Add login with Google (OAuth)',
          hours: 2.5,
          description: 'First line of the description.\nSecond line of the description.',
          criteria: ['A valid token returns 200', 'An expired token returns 401'],
        },
        { summary: 'Build the sign-up form', hours: 4, description: '', criteria: [] },
      ],
      total: 9.5,
      notes: 'The confirmation email reuses the mail adapter.',
    })
  })

  test('reads the tasks of a later story without notes', () => {
    expect(proposalOf(QUESTIONS.tasksSecondStory)).toMatchObject({
      kind: 'tasks',
      story: { key: 'SCRUM-14', title: 'Inicio de sesión', points: 3, position: 2, total: 3 },
      total: 9.5,
      notes: '',
    })
  })

  test('has no proposal in a pause of the Developer for its questions', () => {
    expect(proposalOf(QUESTIONS.developerAsksEstimate)).toBeNull()
    expect(proposalOf(QUESTIONS.developerAsksTasks)).toBeNull()
  })

  test('does not read a question whose text it does not know, so the screen shows it as written', () => {
    expect(proposalOf(null)).toBeNull()
    expect(proposalOf('The Developer needs the repository URL before it can go on.')).toBeNull()
    expect(proposalOf(QUESTIONS.tasks.replace(/^Total: .*$/m, ''))).toBeNull()
    expect(proposalOf(QUESTIONS.selection.replace(/^In the sprint .*$/m, 'In the sprint:'))).toBeNull()
  })
})

describe('developerAsksText', () => {
  test('says in Spanish what the Developer needs the answers for', () => {
    expect(developerAsksText(QUESTIONS.developerAsksEstimate)).toBe(
      'El Developer necesita tus respuestas para estimar las historias candidatas.',
    )
    expect(developerAsksText(QUESTIONS.developerAsksTasks)).toBe(
      'El Developer necesita tus respuestas para dividir SCRUM-14 en subtareas.',
    )
  })

  test('has no text for a question that is not a pause of the Developer', () => {
    expect(developerAsksText(null)).toBeNull()
    expect(developerAsksText(QUESTIONS.selection)).toBeNull()
    expect(developerAsksText(QUESTIONS.tasks)).toBeNull()
  })
})
