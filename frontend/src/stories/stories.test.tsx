import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { Backlog, Question, Story, StoryRun } from './model/backlog'
import { QUESTIONS } from './model/questions.fixture'
import { QUESTIONNAIRE } from '../survey/survey.fixture'
import { shimDialog } from '../survey/testing'
import { startRunHistory } from './history'
import StoriesPage from './StoriesPage'

type Reply = { status?: number; body: unknown; hold?: Promise<void> }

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
    await reply.hold
    return new Response(JSON.stringify(reply.body), {
      status: reply.status ?? 200,
      headers: { 'Content-Type': 'application/json' },
    })
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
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

function run(changes: Partial<StoryRun> = {}): StoryRun {
  return { id: 'run-1', flow: 'generate', status: 'waiting', question: null, questions: [], summary: null, mine: true, ...changes }
}

function backlog(changes: Partial<Backlog> = {}): Backlog {
  return {
    instruction: 'Historias para que los profesores reserven salas',
    context: '# Reserva de Salas: documento de visión\n\nLos profesores reservan salas.',
    product_goal: '',
    stories: [],
    run: run(),
    kickoff_done: false,
    ...changes,
  }
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <StoriesPage />
    </QueryClientProvider>,
  )
}

function sent(route: string) {
  return requests.filter((request) => request.route === route).map((request) => request.body)
}

const asked: Question[] = [
  {
    header: 'Anticipación',
    question: '¿Con cuánta anticipación se debe hacer una reserva?',
    options: [
      { label: '24 horas', description: 'Un día hábil antes.' },
      { label: '48 horas', description: 'Dos días antes.' },
    ],
    multi_select: false,
  },
  {
    header: 'Salas esp.',
    question: '¿Qué salas necesitan aprobación?',
    options: [
      { label: 'Laboratorios', description: 'Los laboratorios de computación.' },
      { label: 'Auditorio', description: 'El auditorio de la facultad.' },
    ],
    multi_select: true,
  },
]

test('without a backlog, the form starts the generation with the instruction and the context', async () => {
  replies['GET /api/backlog'] = [{ status: 404, body: { detail: 'No backlog' } }, { body: backlog({ run: run({ status: 'running' }) }) }]
  replies['POST /api/backlog'] = { body: run({ status: 'running' }) }

  renderPage()
  fireEvent.click(await screen.findByRole('button', { name: 'Generar el backlog' }))
  expect(screen.getByText('Escribe la instrucción: qué historias le pides al PO.')).toBeTruthy()

  fireEvent.change(screen.getByLabelText('Instrucción'), { target: { value: 'Historias para reservar salas' } })
  fireEvent.change(screen.getByLabelText(/Contexto/), { target: { value: '# Visión\n\nReservar salas.' } })
  fireEvent.click(screen.getByRole('button', { name: 'Generar el backlog' }))

  await screen.findByText(/El PO está leyendo el contexto/)
  expect(sent('POST /api/backlog')).toEqual([{ instruction: 'Historias para reservar salas', context: '# Visión\n\nReservar salas.' }])
})

function pdfFile() {
  return new File(['%PDF-1.4 hola'], 'contexto_equipos.pdf', { type: 'application/pdf' })
}

async function startWith(file: File) {
  replies['GET /api/backlog'] = [{ status: 404, body: { detail: 'No backlog' } }, { body: backlog({ run: run({ status: 'running' }) }) }]
  replies['POST /api/backlog'] = replies['POST /api/backlog'] ?? { body: run({ status: 'running' }) }
  renderPage()
  fireEvent.change(await screen.findByLabelText('Instrucción'), { target: { value: 'Historias para reservar salas' } })
  fireEvent.change(screen.getByLabelText('Cargar archivo'), { target: { files: [file] } })
}

test('a PDF is sent to the agent without showing its text', async () => {
  await startWith(pdfFile())

  expect(await screen.findByText(/Se enviará/)).toBeTruthy()
  expect(screen.getByText('contexto_equipos.pdf')).toBeTruthy()
  expect(screen.queryByRole('textbox', { name: /Contexto/ })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Generar el backlog' }))

  await waitFor(() => expect(sent('POST /api/backlog')).toHaveLength(1))
  expect(sent('POST /api/backlog')).toEqual([{ instruction: 'Historias para reservar salas', document: btoa('%PDF-1.4 hola') }])
})

test('Quitar goes back to an empty text box and sends the pasted text', async () => {
  await startWith(pdfFile())

  fireEvent.click(await screen.findByRole('button', { name: 'Quitar' }))
  const box = await screen.findByRole('textbox', { name: /Contexto/ })
  expect((box as HTMLTextAreaElement).value).toBe('')
  await waitFor(() => expect(document.activeElement).toBe(box))
  fireEvent.change(box, { target: { value: '# Visión' } })
  fireEvent.click(screen.getByRole('button', { name: 'Generar el backlog' }))

  await waitFor(() => expect(sent('POST /api/backlog')).toHaveLength(1))
  expect(sent('POST /api/backlog')).toEqual([{ instruction: 'Historias para reservar salas', context: '# Visión' }])
})

test('a PDF over 10 MB is refused before sending', async () => {
  const file = pdfFile()
  Object.defineProperty(file, 'size', { value: 10 * 1024 * 1024 + 1 })
  await startWith(file)

  expect(await screen.findByText('contexto_equipos.pdf pesa más de 10 MB. Prueba con un PDF más liviano o pega el texto.')).toBeTruthy()
  expect(screen.queryByText(/Se enviará/)).toBeNull()
  expect(screen.getByRole('textbox', { name: /Contexto/ })).toBeTruthy()
})

test('an unreadable PDF says why in Spanish', async () => {
  replies['POST /api/backlog'] = { status: 422, body: { detail: 'The document has no text to read' } }
  await startWith(pdfFile())

  await screen.findByText(/Se enviará/)
  fireEvent.click(screen.getByRole('button', { name: 'Generar el backlog' }))

  expect(
    await screen.findByText(
      'No se pudo leer contexto_equipos.pdf: no tiene texto (puede ser escaneado). Prueba con el documento original o pega el texto.',
    ),
  ).toBeTruthy()
})

test('the questions with options are answered with one answer per question, in order', async () => {
  replies['GET /api/backlog'] = { body: backlog({ run: run({ question: QUESTIONS.asks, questions: asked }) }) }
  replies['POST /api/backlog/run/answer'] = { body: run({ status: 'running' }) }

  renderPage()
  fireEvent.click(await screen.findByRole('radio', { name: /^24 horas/ }))
  expect(screen.getAllByText('Queda pendiente para resolver con el cliente.').length).toBe(asked.length)
  fireEvent.click(screen.getByRole('button', { name: 'Enviar respuestas' }))
  expect(screen.getByText('Elige una opción, escribe otra respuesta o marca «No sé».')).toBeTruthy()
  expect(sent('POST /api/backlog/run/answer')).toEqual([])

  fireEvent.click(screen.getByRole('checkbox', { name: /^Auditorio/ }))
  fireEvent.click(screen.getByRole('checkbox', { name: /^Laboratorios/ }))
  fireEvent.click(screen.getByRole('button', { name: 'Enviar respuestas' }))

  await waitFor(() => expect(sent('POST /api/backlog/run/answer')).toHaveLength(1))
  expect(sent('POST /api/backlog/run/answer')[0]).toEqual({
    answers: [
      { selected: ['24 horas'], other: '', unknown: false },
      { selected: ['Laboratorios', 'Auditorio'], other: '', unknown: false },
    ],
  })
})

test('a story in review shows its parts and is rejected with the word the backend reads', async () => {
  replies['GET /api/backlog'] = { body: backlog({ run: run({ question: QUESTIONS.review }) }) }
  replies['POST /api/backlog/run/answer'] = { body: run({ status: 'running' }) }

  renderPage()
  // The story's pending question, once in the story and once in the agent's original text behind its toggle.
  expect(await screen.findAllByText('¿Hasta cuántas horas antes del inicio se puede cancelar una reserva?')).toHaveLength(2)
  expect(screen.getByText('3 de 6 · Espera tu respuesta')).toBeTruthy()
  expect(screen.getByText('US-4 a US-6')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Rechazar' }))

  await waitFor(() => expect(sent('POST /api/backlog/run/answer')).toEqual([{ answer: 'rechazar' }]))
})

test('after a decision, the focus waits on the title of the station that asks next', async () => {
  replies['GET /api/backlog'] = [
    { body: backlog({ run: run({ question: QUESTIONS.goal }) }) },
    { body: backlog({ run: run({ question: QUESTIONS.reviewWithoutPending }) }) },
  ]
  replies['POST /api/backlog/run/answer'] = { body: run({ status: 'running' }) }

  renderPage()
  const approve = await screen.findByRole('button', { name: 'Aprobar' })
  approve.focus()
  fireEvent.click(approve)

  await waitFor(() => expect(document.activeElement?.tagName).toBe('H2'))
  expect(document.activeElement?.textContent).toMatch(/^US-1 Consultar la disponibilidad/)
})

test('pointing at Aprobar lights the rail only while its question stands', async () => {
  replies['GET /api/backlog'] = [
    { body: backlog({ run: run({ question: QUESTIONS.goal }) }) },
    { body: backlog({ run: run({ question: QUESTIONS.reviewWithoutPending }) }) },
  ]
  replies['POST /api/backlog/run/answer'] = { body: run({ status: 'running' }) }
  const line = () => screen.getByRole('list', { name: 'Recorrido del backlog' })

  renderPage()
  const approve = await screen.findByRole('button', { name: 'Aprobar' })
  fireEvent.pointerEnter(approve, { pointerType: 'mouse' })
  expect(line().className).toContain('agenda--preview')
  fireEvent.click(approve)

  // The button leaves with its question without a blur or a pointer leave: the next question starts unlit.
  await screen.findByRole('heading', { name: /^US-1 Consultar la disponibilidad/ })
  expect(line().className).not.toContain('agenda--preview')
})

function story(id: string, status: string, key: string): Story {
  return {
    id,
    as_a: 'profesor',
    i_want: 'reservar una sala disponible',
    so_that: 'tener dónde hacer clases',
    acceptance_criteria: ['Dado que la sala está libre, cuando la reservo, entonces queda reservada.'],
    source: 'El profesor reserva una sala disponible.',
    open_questions: [],
    status,
    tracker_key: key,
  }
}

test('a generated backlog lists each story with its decision and its key in Jira', async () => {
  replies['GET /api/backlog'] = {
    body: backlog({
      product_goal: 'Que los profesores reserven salas sin dobles reservas.',
      stories: [story('US-1', 'approved', 'SCRUM-41'), story('US-2', 'rejected', '')],
      run: run({ status: 'finished', summary: 'US-1: saved as SCRUM-41' }),
    }),
  }

  renderPage()
  expect(await screen.findByText('SCRUM-41')).toBeTruthy()
  expect(screen.getByText('Que los profesores reserven salas sin dobles reservas.')).toBeTruthy()
  expect(screen.getByText('Rechazada')).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Aprobar' })).toBeNull()

  // Each decided story keeps one line; its state opens it, and is named with its station.
  const criterion = () => screen.getAllByText('Dado que la sala está libre, cuando la reservo, entonces queda reservada.')[0]
  const approved = screen.getByRole('button', { name: 'US-1 Reservar una sala disponible Aprobada · SCRUM-41' })
  expect(approved.getAttribute('aria-expanded')).toBe('false')
  expect(criterion().closest('[hidden]')).not.toBeNull()
  fireEvent.click(approved)
  expect(approved.getAttribute('aria-expanded')).toBe('true')
  expect(criterion().closest('[hidden]')).toBeNull()
})

const ADDED_REVIEW = QUESTIONS.reviewWithoutPending.replace('Story 1 of 6', 'Story 1 of 1').replace('[US-1]', '[US-2]')

/** A backlog after the kickoff, with a story added outside it as its current run. */
function added(changes: Partial<StoryRun>): Backlog {
  return backlog({
    kickoff_done: true,
    stories: [story('US-1', 'approved', 'SCRUM-41')],
    run: run({ id: 'run-2', flow: 'add', ...changes }),
  })
}

test('abandoning an added story does not talk about generating the backlog', async () => {
  replies['GET /api/backlog'] = { body: added({ question: ADDED_REVIEW }) }

  renderPage()
  fireEvent.click(await screen.findByRole('button', { name: 'Abandonar' }))

  expect(screen.getByText('¿Abandonar la historia nueva? Se cierra sin guardarla; después puedes pedirla de nuevo.')).toBeTruthy()
})

test('an added story in review is named in the line by its key and title', async () => {
  replies['GET /api/backlog'] = { body: added({ question: ADDED_REVIEW }) }

  renderPage()

  expect(await screen.findByRole('heading', { name: /^US-2 Consultar la disponibilidad/ })).toBeTruthy()
})

test('while a story is added, the close promises to publish only that story', async () => {
  replies['GET /api/backlog'] = { body: added({ question: ADDED_REVIEW }) }

  renderPage()

  expect(await screen.findByText('Si apruebas la historia nueva, el PO la publica en Jira.')).toBeTruthy()
  expect(screen.queryByText('El PO publica en Jira las historias que apruebes.')).toBeNull()
})

test('after an abandoned added story, the sign says what was abandoned', async () => {
  replies['GET /api/backlog'] = { body: added({ status: 'abandoned' }) }

  renderPage()

  expect(await screen.findByText('Historia nueva sin guardar')).toBeTruthy()
})

test('an added story led by another machine says so', async () => {
  replies['GET /api/backlog'] = { body: added({ question: QUESTIONS.asks, questions: asked, mine: false }) }

  renderPage()

  expect(await screen.findByText(/Esta historia la pidió otra máquina/)).toBeTruthy()
  expect(screen.getByText('La respuesta se da desde la máquina que pidió esta historia.')).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Enviar respuestas' })).toBeNull()
})

test('while the PO writes the added story, its station says so', async () => {
  replies['GET /api/backlog'] = { body: added({ status: 'running' }) }
  startRunHistory('run-2')

  renderPage()

  expect(await screen.findByText(/El PO está escribiendo la historia que pediste/)).toBeTruthy()
})

test('after the kickoff, the form asks the PO for a new story and the line follows it', async () => {
  replies['GET /api/backlog'] = [
    { body: backlog({ kickoff_done: true, stories: [story('US-1', 'approved', 'SCRUM-41')], run: run({ flow: 'add', status: 'finished' }) }) },
    { body: added({ status: 'running' }) },
  ]
  replies['POST /api/backlog/stories'] = { body: run({ id: 'run-2', flow: 'add', status: 'running' }) }

  renderPage()
  fireEvent.change(await screen.findByLabelText('Qué historia necesitas'), { target: { value: '  Cancelar una reserva  ' } })
  fireEvent.click(screen.getByRole('button', { name: 'Pedir la historia' }))

  await screen.findByText(/El PO está escribiendo la historia que pediste/)
  expect(sent('POST /api/backlog/stories')).toEqual([{ request: 'Cancelar una reserva' }])
  expect(screen.queryByRole('button', { name: 'Pedir la historia' })).toBeNull()
})

test('pressing the keys again while the story is asked for does not ask twice', async () => {
  let release = () => {}
  replies['GET /api/backlog'] = [
    { body: backlog({ kickoff_done: true, run: run({ flow: 'add', status: 'finished' }) }) },
    { body: added({ status: 'running' }) },
  ]
  replies['POST /api/backlog/stories'] = {
    body: run({ id: 'run-2', flow: 'add', status: 'running' }),
    hold: new Promise((resolve) => {
      release = resolve
    }),
  }

  renderPage()
  const field = await screen.findByLabelText('Qué historia necesitas')
  fireEvent.change(field, { target: { value: 'Cancelar una reserva' } })
  fireEvent.keyDown(field, { key: 'Enter', ctrlKey: true })
  await screen.findByRole('button', { name: 'Pidiendo…' })
  fireEvent.keyDown(field, { key: 'Enter', ctrlKey: true })
  release()

  await screen.findByText(/El PO está escribiendo la historia que pediste/)
  expect(sent('POST /api/backlog/stories')).toEqual([{ request: 'Cancelar una reserva' }])
})

test('an empty request is not sent', async () => {
  replies['GET /api/backlog'] = { body: backlog({ kickoff_done: true, run: run({ flow: 'add', status: 'finished' }) }) }

  renderPage()
  fireEvent.change(await screen.findByLabelText('Qué historia necesitas'), { target: { value: '   ' } })
  fireEvent.click(screen.getByRole('button', { name: 'Pedir la historia' }))

  expect(screen.getByText('Escribe qué historia necesitas.')).toBeTruthy()
  expect(sent('POST /api/backlog/stories')).toEqual([])
})

test('a run opened elsewhere in the meantime is reported and the request is kept', async () => {
  replies['GET /api/backlog'] = { body: backlog({ kickoff_done: true, run: run({ flow: 'add', status: 'finished' }) }) }
  replies['POST /api/backlog/stories'] = {
    status: 409,
    body: { detail: 'The backlog already has an open run: finish it or abandon it first' },
  }

  renderPage()
  const field = await screen.findByLabelText('Qué historia necesitas')
  fireEvent.change(field, { target: { value: 'Cancelar una reserva' } })
  fireEvent.click(screen.getByRole('button', { name: 'Pedir la historia' }))

  expect(await screen.findByText(/No se pudo pedir la historia/)).toBeTruthy()
  expect((field as HTMLTextAreaElement | HTMLInputElement).value).toBe('Cancelar una reserva')
})

test.each([
  ['before the kickoff', backlog({ kickoff_done: false, run: run({ status: 'abandoned' }) })],
  ['while a run is open', added({ status: 'waiting', question: ADDED_REVIEW })],
])('the form is not offered %s', async (_, current) => {
  replies['GET /api/backlog'] = { body: current }

  renderPage()

  await screen.findByRole('heading', { name: 'Backlog del producto' })
  expect(screen.queryByRole('button', { name: 'Pedir la historia' })).toBeNull()
})

test('after the kickoff, an abandoned added story offers asking again, not generating again', async () => {
  replies['GET /api/backlog'] = { body: backlog({ kickoff_done: true, stories: [], run: run({ flow: 'add', status: 'abandoned' }) }) }

  renderPage()

  expect(await screen.findByRole('button', { name: 'Pedir la historia' })).toBeTruthy()
  expect(screen.queryByRole('heading', { name: 'Generar de nuevo' })).toBeNull()
})

const SURVEY = 'GET /api/survey/user_stories/sessions/run-1'

function withSurvey(current: StoryRun) {
  shimDialog()
  replies['GET /api/survey/user_stories'] = { body: QUESTIONNAIRE }
  replies[SURVEY] = { body: [] }
  replies['GET /api/backlog'] = { body: backlog({ run: current }) }
}

test('the survey opens when the generation this machine led finishes', async () => {
  withSurvey(run({ status: 'finished' }))

  renderPage()

  const dialog = await screen.findByRole('dialog', { name: '¿Qué tal fue la sesión?' })
  expect(dialog.textContent).toContain('Historias de usuario')
  expect(dialog.textContent).toContain('Backlog generado')
})

test.each([
  ['was abandoned', run({ status: 'abandoned' })],
  ['is still open', run({ status: 'waiting' })],
  ['was led by another machine', run({ status: 'finished', mine: false })],
  ['only added stories', run({ status: 'finished', flow: 'add' })],
])('the survey is not asked when the run %s', async (_, current) => {
  withSurvey(current)

  renderPage()

  await screen.findByRole('heading', { name: 'Backlog del producto' })
  expect(sent(SURVEY)).toHaveLength(0)
  expect(screen.queryByRole('dialog')).toBeNull()
})

test('while the kickoff survey is unanswered, no story is asked for', async () => {
  withSurvey(run({ status: 'finished' }))
  replies['GET /api/backlog'] = {
    body: backlog({ kickoff_done: true, stories: [story('US-1', 'approved', 'SCRUM-41')], run: run({ status: 'finished' }) }),
  }

  renderPage()

  await screen.findByRole('dialog', { name: '¿Qué tal fue la sesión?' })
  expect(screen.queryByRole('button', { name: 'Pedir la historia' })).toBeNull()
})

test('once the kickoff survey is answered, a story can be asked for', async () => {
  withSurvey(run({ status: 'finished' }))
  replies[SURVEY] = { body: [{ moment: 'end', answers: [], scale: [], at: '2026-12-12T10:00:00Z' }] }
  replies['GET /api/backlog'] = {
    body: backlog({ kickoff_done: true, stories: [story('US-1', 'approved', 'SCRUM-41')], run: run({ status: 'finished' }) }),
  }

  renderPage()

  expect(await screen.findByRole('button', { name: 'Pedir la historia' })).toBeTruthy()
  expect(screen.queryByRole('dialog')).toBeNull()
})
