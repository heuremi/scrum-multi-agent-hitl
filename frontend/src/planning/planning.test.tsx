import { focusManager, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { Planning, Sprint } from './model/planning'
import { QUESTIONS } from './model/questions.fixture'
import { QUESTIONNAIRE } from '../survey/survey.fixture'
import { shimDialog } from '../survey/testing'
import PlanningPage from './PlanningPage'

type Reply = { status?: number; body: unknown }

let replies: Record<string, Reply | Reply[]>
let requests: { route: string; body: unknown }[]

beforeEach(() => {
  replies = {}
  requests = []
  localStorage.clear()
  vi.stubGlobal('fetch', async (request: Request) => {
    const route = `${request.method} ${new URL(request.url).pathname}`
    const text = await request.text()
    requests.push({ route, body: text ? JSON.parse(text) : undefined })
    const reply = nextReply(route)
    return new Response(JSON.stringify(reply.body), {
      status: reply.status ?? 200,
      headers: { 'Content-Type': 'application/json' },
    })
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
  focusManager.setFocused(undefined)
})

function nextReply(route: string): Reply {
  const reply = replies[route]
  if (!reply) {
    return { status: 500, body: { detail: `No reply for ${route}` } }
  }
  if (Array.isArray(reply)) {
    return reply.length > 1 ? reply.shift()! : reply[0]
  }
  return reply
}

function planning(changes: Partial<Planning> = {}): Planning {
  return {
    id: 'planning-1',
    sprint_number: 1,
    capacity: 20,
    weeks: 2,
    status: 'waiting',
    question: null,
    questions: [],
    outcome: null,
    summary: null,
    mine: true,
    ...changes,
  }
}

function sprint(changes: Partial<Planning> = {}): Sprint {
  return { number: 1, tracker_id: null, sprint_backlog: {}, pending_tasks: [], planning: planning(changes) }
}

/** retryDelay: the wait between the retries a query asks for itself; the library's default when not given. */
function renderPage(retryDelay?: number) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, retryDelay }, mutations: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <PlanningPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const NO_SPRINT = { status: 404, body: { detail: 'No sprint planning has been started' } }
const BACKLOG = { instruction: 'Historias', context: '', product_goal: '', stories: [], run: null }

test('without the kickoff the planning cannot start and leads to the user stories', async () => {
  replies['GET /api/sprint'] = NO_SPRINT
  replies['GET /api/backlog'] = { status: 404, body: { detail: 'There is no backlog yet: generate it first' } }
  renderPage()

  expect(await screen.findByText('Primero, la ceremonia de inicio')).toBeTruthy()
  expect(screen.getByRole('link', { name: 'Ir a Historias de usuario' }).getAttribute('href')).toBe('/stories')
  expect(screen.queryByRole('button', { name: 'Empezar el planning' })).toBeNull()
})

test('a backlog whose kickoff did not finish also leads to the user stories', async () => {
  replies['GET /api/sprint'] = NO_SPRINT
  replies['GET /api/backlog'] = { body: { ...BACKLOG, kickoff_done: false } }
  renderPage()

  expect(await screen.findByRole('link', { name: 'Ir a Historias de usuario' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Empezar el planning' })).toBeNull()
})

test('after the kickoff the first planning starts with the form', async () => {
  replies['GET /api/sprint'] = NO_SPRINT
  replies['GET /api/backlog'] = { body: { ...BACKLOG, kickoff_done: true } }
  renderPage()

  expect(await screen.findByRole('button', { name: 'Empezar el planning' })).toBeTruthy()
  expect(screen.queryByText('Primero, la ceremonia de inicio')).toBeNull()
})

test('when the backlog cannot be read the form stays and the server has the last word', async () => {
  replies['GET /api/sprint'] = NO_SPRINT
  replies['GET /api/backlog'] = { status: 500, body: { detail: 'boom' } }
  renderPage(0) // useBacklog retries a 500 twice; without waiting between them

  expect(await screen.findByRole('button', { name: 'Empezar el planning' })).toBeTruthy()
  expect(requests.filter((request) => request.route === 'GET /api/backlog')).toHaveLength(3)
})

const PUBLISHED_ELSEWHERE: Partial<Planning> = { status: 'finished', outcome: 'completed', mine: false }

test('with tasks of the sprint still pending the next sprint waits and leads to the tasks', async () => {
  replies['GET /api/sprint'] = { body: { ...sprint(PUBLISHED_ELSEWHERE), pending_tasks: ['SCRUM-12', 'SCRUM-14'] } }
  renderPage()

  expect(await screen.findByText('Primero, termina el sprint en curso')).toBeTruthy()
  expect(screen.getByText(/SCRUM-12, SCRUM-14/)).toBeTruthy()
  expect(screen.getByRole('link', { name: 'Ir a Desarrollo de tareas' }).getAttribute('href')).toBe('/tasks')
  expect(screen.queryByRole('button', { name: 'Empezar planning' })).toBeNull()
})

test('with every task completed the next sprint starts with the form', async () => {
  replies['GET /api/sprint'] = { body: sprint(PUBLISHED_ELSEWHERE) }
  renderPage()

  expect(await screen.findByRole('button', { name: 'Empezar planning' })).toBeTruthy()
  expect(screen.queryByText('Primero, termina el sprint en curso')).toBeNull()
})

test('an open planning shows no notice about pending tasks', async () => {
  replies['GET /api/sprint'] = { body: { ...sprint({ status: 'waiting', mine: false }), pending_tasks: ['SCRUM-12'] } }
  renderPage()

  await screen.findByRole('heading', { name: 'Sprint 1' })
  expect(screen.queryByText('Primero, termina el sprint en curso')).toBeNull()
})

test('pointing at Aprobar lights the rail only while its question stands', async () => {
  replies['GET /api/sprint'] = [{ body: sprint({ question: QUESTIONS.goal }) }, { body: sprint({ question: QUESTIONS.candidates }) }]
  replies['POST /api/sprint/planning/answer'] = { body: planning({ status: 'running' }) }
  const agenda = () => screen.getByRole('list', { name: 'Recorrido del planning' })

  renderPage()
  const approve = await screen.findByRole('button', { name: 'Aprobar' })
  fireEvent.pointerEnter(approve, { pointerType: 'mouse' })
  expect(agenda().className).toContain('agenda--preview')
  fireEvent.click(approve)

  // The button leaves with its question without a pointer leave: the next question starts unlit.
  await screen.findByText('Panel de administración')
  expect(agenda().className).not.toContain('agenda--preview')
})

function sent(route: string) {
  return requests.filter((request) => request.route === route)
}

const STORAGE = {
  header: 'History',
  question: 'Where is the history stored today?',
  multi_select: false,
  options: [
    { label: 'Session memory', description: 'Only while the app runs.' },
    { label: 'Per user', description: 'It survives restarts.' },
  ],
}
const ROOMS = { header: 'Rooms', question: 'How is the room detail shown?', multi_select: false, options: [] }

test('the questions of the Developer while it estimates are answered with options instead of a review', async () => {
  replies['GET /api/sprint'] = [
    { body: sprint({ question: QUESTIONS.developerAsksEstimate, questions: [STORAGE, ROOMS] }) },
    { body: sprint({ status: 'running' }) },
  ]
  replies['POST /api/sprint/planning/answer'] = { status: 202, body: planning({ status: 'running' }) }

  renderPage()
  expect(await screen.findByText('El Developer necesita tus respuestas para estimar las historias candidatas.')).toBeTruthy()
  expect(screen.queryByText(QUESTIONS.developerAsksEstimate)).toBeNull()
  expect(screen.queryByRole('button', { name: 'Aprobar' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Pedir cambios' })).toBeNull()
  fireEvent.click(screen.getByRole('radio', { name: /^Session memory/ }))
  fireEvent.click(screen.getByRole('checkbox', { name: /^No sé/ }))
  fireEvent.click(screen.getByRole('button', { name: 'Enviar respuestas' }))

  // The answered pause keeps the planning at the estimate while the Developer goes on.
  expect(await screen.findByText(/El Developer está estimando las historias/)).toBeTruthy()
  expect(sent('POST /api/sprint/planning/answer')[0].body).toEqual({
    answers: [
      { selected: ['Session memory'], other: '', unknown: false },
      { selected: [], other: '', unknown: true },
    ],
  })
})

test('the questions of the Developer while it breaks a story down name that story', async () => {
  replies['GET /api/sprint'] = { body: sprint({ question: QUESTIONS.developerAsksTasks, questions: [STORAGE] }) }

  renderPage()
  expect(await screen.findByText('El Developer necesita tus respuestas para dividir SCRUM-14 en subtareas.')).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Enviar respuesta' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Aprobar' })).toBeNull()
})

test('questions behind a pause the screen does not know are still answered with the form', async () => {
  replies['GET /api/sprint'] = { body: sprint({ question: 'The Developer needs your answers.', questions: [STORAGE] }) }

  renderPage()
  expect(await screen.findByRole('radio', { name: /^Session memory/ })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Pedir cambios' })).toBeNull()
})

test('new questions that arrive while the page waits start a fresh form', async () => {
  replies['GET /api/sprint'] = [
    { body: sprint({ question: QUESTIONS.developerAsksEstimate, questions: [ROOMS] }) },
    { body: sprint({ question: QUESTIONS.developerAsksEstimate, questions: [STORAGE, ROOMS] }) },
  ]

  renderPage()
  fireEvent.change(await screen.findByLabelText('Tu respuesta: How is the room detail shown?'), {
    target: { value: 'A screen' },
  })
  act(() => focusManager.setFocused(false))
  act(() => focusManager.setFocused(true))

  expect(await screen.findByRole('radio', { name: /^Session memory/ })).toBeTruthy()
  expect((screen.getByLabelText('Tu respuesta: How is the room detail shown?') as HTMLTextAreaElement).value).toBe('')
})

test('the questions of a planning another machine drives are listed without a form', async () => {
  replies['GET /api/sprint'] = {
    body: sprint({ question: QUESTIONS.developerAsksEstimate, questions: [STORAGE], mine: false }),
  }

  renderPage()
  expect(await screen.findByText(/Where is the history stored today\?/)).toBeTruthy()
  expect(screen.queryByRole('button', { name: /Enviar respuesta/ })).toBeNull()
  expect(screen.getByText('La respuesta se da desde la máquina que conduce este planning.')).toBeTruthy()
})

const SURVEY = 'GET /api/survey/sprint_planning/sessions/planning-1'

function withSurvey(changes: Partial<Planning>) {
  shimDialog()
  replies['GET /api/survey/sprint_planning'] = { body: { ...QUESTIONNAIRE, flow: 'sprint_planning' } }
  replies[SURVEY] = { body: [] }
  replies['GET /api/sprint'] = { body: sprint(changes) }
}

test.each([
  ['published its sprint', 'completed', 'Sprint publicado'],
  ['ran out of review rounds', 'planning_limit_reached', 'Propuesta no aprobada'],
])('the survey opens when the planning this machine led %s', async (_, outcome, note) => {
  withSurvey({ status: 'finished', outcome })

  renderPage()

  const dialog = await screen.findByRole('dialog', { name: '¿Qué tal fue la sesión?' })
  expect(dialog.textContent).toContain('Sprint planning · Sprint 1')
  expect(dialog.textContent).toContain(note)
})

test.each<[string, Partial<Planning>]>([
  ['was abandoned', { status: 'abandoned' }],
  ['is still open', { status: 'waiting' }],
  ['was led by another machine', { status: 'finished', outcome: 'completed', mine: false }],
])('the survey is not asked when the planning %s', async (_, changes) => {
  withSurvey(changes)

  renderPage()

  await screen.findByRole('heading', { name: 'Sprint 1' })
  expect(requests.filter((request) => request.route === SURVEY)).toHaveLength(0)
  expect(screen.queryByRole('dialog')).toBeNull()
})
