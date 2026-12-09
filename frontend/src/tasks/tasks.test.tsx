import { focusManager, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import DevelopmentPage from './DevelopmentPage'
import type { DevelopmentEvent } from './events'
import { DEVELOPER_ASKS, type Development } from './status'
import TasksPage from './TasksPage'

type Reply = { status?: number; body: unknown }

class FakeEventSource {
  static streams: FakeEventSource[] = []
  url: string
  onmessage: ((message: { data: string; lastEventId: string }) => void) | null = null
  closed = false

  constructor(url: string) {
    this.url = url
    FakeEventSource.streams.push(this)
  }

  listeners: (() => void)[] = []

  addEventListener(_type: string, listener: () => void) {
    this.listeners.push(listener)
  }

  close() {
    this.closed = true
  }

  end() {
    this.listeners.forEach((listener) => listener())
  }

  send(position: number, event: DevelopmentEvent) {
    act(() => this.onmessage?.({ data: JSON.stringify(event), lastEventId: String(position) }))
  }
}

let replies: Record<string, Reply | Reply[]>
let requests: { route: string; body: unknown }[]

beforeEach(() => {
  replies = { 'GET /api/tasks/sprint': { body: { number: 1, tasks: ['SCRUM-25', 'SCRUM-40'] } } }
  requests = []
  FakeEventSource.streams = []
  vi.stubGlobal('EventSource', FakeEventSource)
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
  vi.useRealTimers()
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

function development(changes: Partial<Development> = {}): Development {
  return {
    id: '7c1e9a42-5b1d-4f7e-9a51-2f0c8d3e6b10',
    task_key: 'SCRUM-25',
    status: 'waiting',
    stage: 'plan',
    question: 'Proposed plan:\n1. Add sumar(a, b).\n\nReply "yes" to approve, or describe the changes you want.',
    questions: [],
    outcome: null,
    summary: null,
    pull_request: null,
    mine: true,
    ...changes,
  }
}

const PULL_REQUEST = 'https://github.com/acme/app/pull/7'

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/tasks" element={<TasksPage />} />
          <Route path="/tasks/:key" element={<DevelopmentPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function sent(route: string) {
  return requests.filter((request) => request.route === route)
}

test('the list shows each task with its development', async () => {
  replies['GET /api/tasks'] = {
    body: [
      {
        key: 'SCRUM-18',
        done: true,
        development: development({
          task_key: 'SCRUM-18',
          status: 'finished',
          stage: 'code',
          question: null,
          outcome: 'completed',
        }),
      },
      {
        key: 'SCRUM-31',
        done: false,
        development: development({ task_key: 'SCRUM-31', status: 'running', question: null, mine: false }),
      },
    ],
  }

  renderAt('/tasks')

  const running = (await screen.findByRole('link', { name: 'SCRUM-31' })).closest('tr')!
  expect(within(running).getByText('Developer trabajando')).toBeTruthy()
  expect(within(running).getByText('Otra máquina')).toBeTruthy()
  expect(within(running).getByText('Etapa: Plan')).toBeTruthy()
  const finished = screen.getByRole('link', { name: 'SCRUM-18' })
  expect(finished.getAttribute('href')).toBe('/tasks/SCRUM-18')
  expect(within(finished.closest('tr')!).getByText('Completado')).toBeTruthy()
  expect(within(finished.closest('tr')!).getByText('Sí')).toBeTruthy()
  expect(within(finished.closest('tr')!).queryByText(/Etapa:/)).toBeNull()
})

test('a development that could not open its pull request says so in the list', async () => {
  replies['GET /api/tasks'] = {
    body: [
      {
        key: 'SCRUM-40',
        done: false,
        development: development({
          task_key: 'SCRUM-40',
          status: 'finished',
          stage: 'code',
          question: null,
          outcome: 'commit_failed',
        }),
      },
    ],
  }

  renderAt('/tasks')

  const row = (await screen.findByRole('link', { name: 'SCRUM-40' })).closest('tr')!
  expect(within(row).getByText('Pull request no abierto')).toBeTruthy()
})

test('a development whose pull request was closed says so in the list', async () => {
  replies['GET /api/tasks'] = {
    body: [
      {
        key: 'SCRUM-41',
        done: false,
        development: development({
          task_key: 'SCRUM-41',
          status: 'finished',
          stage: 'pull_request_review',
          question: null,
          outcome: 'pull_request_closed',
          pull_request: PULL_REQUEST,
        }),
      },
    ],
  }

  renderAt('/tasks')

  const row = (await screen.findByRole('link', { name: 'SCRUM-41' })).closest('tr')!
  expect(within(row).getByText('PR cerrado sin mergear')).toBeTruthy()
  expect(within(row).getByText('Etapa: Revisión del PR')).toBeTruthy()
})

test('the review of the pull request is the last stage', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = {
    body: development({ stage: 'pull_request_review', pull_request: PULL_REQUEST }),
  }

  renderAt('/tasks/SCRUM-25')

  const stages = await screen.findByRole('region', { name: 'Etapa' })
  const current = within(stages).getByText('Revisión del PR').closest('li')!
  expect(current.getAttribute('aria-current')).toBe('step')
  expect(current.nextElementSibling).toBeNull()
  expect(within(stages).getAllByText(', hecha')).toHaveLength(3)
})

test('the details link the pull request the development opened', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = {
    body: development({ stage: 'pull_request_review', pull_request: PULL_REQUEST }),
  }

  renderAt('/tasks/SCRUM-25')

  const details = await screen.findByRole('complementary', { name: 'Detalles' })
  const link = within(details).getByRole('link', { name: /app #7/ })
  expect(link.getAttribute('href')).toBe(PULL_REQUEST)
  expect(link.getAttribute('target')).toBe('_blank')
})

test('the details have no pull request before the development opens one', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development() }

  renderAt('/tasks/SCRUM-25')

  const details = await screen.findByRole('complementary', { name: 'Detalles' })
  expect(within(details).queryByText('Pull request')).toBeNull()
})

test('the details show the stage the development is in', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development({ stage: 'code' }) }

  renderAt('/tasks/SCRUM-25')

  const stages = await screen.findByRole('region', { name: 'Etapa' })
  const current = within(stages).getByText('Código').closest('li')!
  expect(current.getAttribute('aria-current')).toBe('step')
  expect(within(stages).getAllByText(', hecha')).toHaveLength(2)
  expect(within(stages).getByRole('status').textContent).toBe('Etapa: Código')
})

test('a development without a stage says so', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development({ status: 'running', stage: null, question: null }) }

  renderAt('/tasks/SCRUM-25')

  expect(await screen.findByText('Todavía no empieza la primera etapa.')).toBeTruthy()
  expect(screen.queryByRole('listitem', { current: 'step' })).toBeNull()
})

test('a finished development recorded before stages shows no stages ahead', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = {
    body: development({ status: 'finished', stage: null, question: null, outcome: 'completed' }),
  }

  renderAt('/tasks/SCRUM-25')

  const stages = await screen.findByRole('region', { name: 'Etapa' })
  expect(within(stages).getByText('Este desarrollo no registró su etapa.')).toBeTruthy()
  expect(within(stages).queryByRole('list')).toBeNull()
})

test('starting a development opens it with the key the API returns', async () => {
  replies['GET /api/tasks'] = { body: [] }
  const started = development({ task_key: 'SCRUM-40', status: 'running', question: null })
  replies['POST /api/tasks/scrum-40/development'] = { status: 202, body: started }
  replies['GET /api/tasks/SCRUM-40/development'] = { body: started }

  renderAt('/tasks')
  fireEvent.change(screen.getByLabelText('Key de la tarea'), { target: { value: ' scrum-40 ' } })
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar desarrollo' }))

  expect(await screen.findByRole('heading', { level: 1, name: 'SCRUM-40' })).toBeTruthy()
  expect(screen.getByText(/El Developer está trabajando/)).toBeTruthy()
})

test('a rejected start shows the message of the API', async () => {
  replies['GET /api/tasks'] = { body: [] }
  replies['POST /api/tasks/SCRUM-25/development'] = {
    status: 409,
    body: { detail: 'SCRUM-25 already has an open development' },
  }

  renderAt('/tasks')
  fireEvent.change(screen.getByLabelText('Key de la tarea'), { target: { value: 'SCRUM-25' } })
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar desarrollo' }))

  expect((await screen.findByRole('alert')).textContent).toContain('SCRUM-25 already has an open development')
})

const REPO_URL = "The working directory /w is empty. Reply with the URL of the project's repository to clone it there."

test('answering sends the text and shows the Developer working again', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = {
    body: development({ stage: 'prepare_repo', question: REPO_URL }),
  }
  replies['POST /api/tasks/SCRUM-25/development/answer'] = {
    status: 202,
    body: development({ status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  expect(await screen.findByText(/The working directory/)).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Aprobar' })).toBeNull()
  fireEvent.change(screen.getByLabelText('Tu respuesta'), { target: { value: 'https://github.com/acme/app' } })
  fireEvent.click(screen.getByRole('button', { name: 'Responder' }))

  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/answer')[0].body).toEqual({ answer: 'https://github.com/acme/app' })
})

test('approving sends «yes» without writing', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development() }
  replies['POST /api/tasks/SCRUM-25/development/answer'] = {
    status: 202,
    body: development({ status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  const approve = await screen.findByRole('button', { name: 'Aprobar' })
  expect((screen.getByRole('button', { name: 'Pedir cambios' }) as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(approve)

  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/answer')[0].body).toEqual({ answer: 'yes' })
})

test('asking for changes sends the text written', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development() }
  replies['POST /api/tasks/SCRUM-25/development/answer'] = {
    status: 202,
    body: development({ status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  await screen.findByRole('button', { name: 'Aprobar' })
  fireEvent.change(screen.getByLabelText('Tu respuesta'), { target: { value: 'Add a test for sumar.' } })
  fireEvent.click(screen.getByRole('button', { name: 'Pedir cambios' }))

  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/answer')[0].body).toEqual({ answer: 'Add a test for sumar.' })
})

test('approving with text written asks before discarding it', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development() }
  replies['POST /api/tasks/SCRUM-25/development/answer'] = {
    status: 202,
    body: development({ status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  await screen.findByRole('button', { name: 'Aprobar' })
  fireEvent.change(screen.getByLabelText('Tu respuesta'), { target: { value: 'Add a test.' } })
  fireEvent.click(screen.getByRole('button', { name: 'Aprobar' }))
  expect(screen.getByText('¿Aprobar sin enviar lo que escribiste? Tu texto se descarta.')).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/answer')).toHaveLength(0)
  fireEvent.click(screen.getByRole('button', { name: 'Sí, aprobar' }))

  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/answer')[0].body).toEqual({ answer: 'yes' })
})

test('the question of the Developer keeps its Markdown format', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = {
    body: development({ question: '## Could not prepare the repository\n\n- **Jira**: SCRUM-25 not found\n\nReply with what the developer needs.' }),
  }

  renderAt('/tasks/SCRUM-25')

  expect(await screen.findByRole('heading', { level: 2, name: 'Could not prepare the repository' })).toBeTruthy()
  expect(screen.getByText('Jira').tagName).toBe('STRONG')
  expect(screen.queryByText(/##/)).toBeNull()
})

test('a step that was cut can be retried', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development({ status: 'stopped', question: null }) }
  replies['POST /api/tasks/SCRUM-25/development/retry'] = {
    status: 202,
    body: development({ status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  fireEvent.click(await screen.findByRole('button', { name: 'Reintentar' }))

  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/retry')).toHaveLength(1)
})

test('abandoning asks for confirmation first', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development() }
  replies['POST /api/tasks/SCRUM-25/development/abandon'] = {
    body: development({ status: 'abandoned', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  fireEvent.click(await screen.findByRole('button', { name: 'Abandonar' }))
  expect(sent('POST /api/tasks/SCRUM-25/development/abandon')).toHaveLength(0)
  fireEvent.click(screen.getByRole('button', { name: 'Sí, abandonar' }))

  expect(await screen.findByText(/Se abandonó este desarrollo/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/abandon')).toHaveLength(1)
})

test('a development of another machine shows no actions', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development({ mine: false }) }

  renderAt('/tasks/SCRUM-25')

  expect(await screen.findByText(/Proposed plan:/)).toBeTruthy()
  expect(screen.getByText(/Solo esa máquina puede responderlo/)).toBeTruthy()
  expect(screen.queryAllByRole('button')).toHaveLength(0)
  expect(screen.queryByLabelText('Tu respuesta')).toBeNull()
  expect(FakeEventSource.streams).toHaveLength(1)
})

test('a development of another machine shows its history and its live activity', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = {
    body: development({ status: 'running', question: null, mine: false }),
  }

  renderAt('/tasks/SCRUM-25')
  await screen.findByText(/El Developer está trabajando/)
  const stream = FakeEventSource.streams[0]
  stream.send(0, { kind: 'tool', title: 'read: src/app.py', detail: '' })
  stream.send(1, { kind: 'question', title: '', detail: 'Proposed plan: add sumar.' })
  stream.send(2, { kind: 'answer', title: '', detail: 'yes' })
  stream.send(3, { kind: 'tool', title: 'edit: src/calc.py', detail: '' })

  expect(screen.getByText('Proposed plan: add sumar.')).toBeTruthy()
  expect(screen.getByText('yes')).toBeTruthy()
  const tab = screen.getByRole('tab', { name: /Actividad/ })
  expect(within(tab).getByText('2')).toBeTruthy()
  fireEvent.click(tab)
  const panel = screen.getByRole('tabpanel')
  expect(within(panel).getByText('src/calc.py')).toBeTruthy()
  expect(within(panel).getByText('Ahora')).toBeTruthy()
})

test('the activity of the Developer arrives live and opens its detail', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development({ status: 'running', question: null }) }

  renderAt('/tasks/SCRUM-25')
  await screen.findByText(/El Developer está trabajando/)
  const stream = FakeEventSource.streams[FakeEventSource.streams.length - 1]
  stream.send(0, { kind: 'tool', title: 'read: src/app.py', detail: 'print("hola")' })
  stream.send(1, { kind: 'text', title: 'Done.', detail: 'Done.' })
  fireEvent.click(screen.getByRole('tab', { name: /Actividad/ }))
  const panel = screen.getByRole('tabpanel')
  fireEvent.click(within(panel).getByRole('button', { name: /read src\/app\.py/ }))

  expect(stream.url).toBe('/api/tasks/SCRUM-25/development/events')
  expect(within(panel).getByText('print("hola")')).toBeTruthy()
  expect(within(panel).getByText('Done.')).toBeTruthy()
  expect(within(panel).getByText('Ahora')).toBeTruthy()
})

test('a new run after the API restarted replaces the old events', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development({ status: 'running', question: null }) }

  renderAt('/tasks/SCRUM-25')
  await screen.findByText(/El Developer está trabajando/)
  const stream = FakeEventSource.streams[0]
  stream.send(0, { kind: 'tool', title: 'read: old.py', detail: '' })
  stream.send(1, { kind: 'tool', title: 'read: older.py', detail: '' })
  stream.send(0, { kind: 'tool', title: 'read: new.py', detail: '' })

  const panel = screen.getByRole('tabpanel')
  expect(within(panel).getByRole('button', { name: /^1 actividad/ })).toBeTruthy()
  expect(within(panel).getByText('new.py')).toBeTruthy()
  expect(screen.queryByText('old.py')).toBeNull()
})

test('the past steps come from the history of the API', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development({ status: 'running', question: null }) }
  const history: DevelopmentEvent[] = [
    { kind: 'run', title: 'plan', detail: '' },
    { kind: 'tool', title: 'read: src/app.py', detail: '' },
    { kind: 'question', title: '', detail: 'Proposed plan: add sumar.' },
    { kind: 'answer', title: '', detail: 'yes' },
    { kind: 'run', title: 'code', detail: '' },
    { kind: 'tool', title: 'edit: src/app.py', detail: '' },
    { kind: 'retry', title: '', detail: '' },
    { kind: 'run', title: 'code', detail: '' },
    { kind: 'tool', title: 'edit: src/calc.py', detail: '' },
  ]

  renderAt('/tasks/SCRUM-25')
  await screen.findByText(/El Developer está trabajando/)
  history.forEach((event, position) => FakeEventSource.streams[0].send(position, event))

  expect(screen.getByText('Proposed plan: add sumar.')).toBeTruthy()
  expect(screen.getByText('yes')).toBeTruthy()
  expect(screen.getByText('El paso se cortó y lo reintentaste.')).toBeTruthy()
  fireEvent.click(screen.getByRole('tab', { name: /Actividad/ }))
  const panel = screen.getByRole('tabpanel')
  expect(within(panel).getAllByRole('listitem')).toHaveLength(3)
  expect(within(panel).queryByText('code')).toBeNull()
})

test('answering keeps the question, the answer and the activity of that step', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development() }
  replies['POST /api/tasks/SCRUM-25/development/answer'] = {
    status: 202,
    body: development({ status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  await screen.findByText(/Proposed plan:/)
  FakeEventSource.streams[0].send(0, { kind: 'tool', title: 'read: README.md', detail: '' })
  FakeEventSource.streams[0].send(1, { kind: 'question', title: '', detail: development().question! })
  expect(screen.getAllByText(/Proposed plan:/)).toHaveLength(1)
  fireEvent.click(screen.getByRole('button', { name: 'Aprobar' }))

  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
  const stream = FakeEventSource.streams[FakeEventSource.streams.length - 1]
  stream.send(2, { kind: 'answer', title: '', detail: 'yes' })
  expect(screen.getByText(/Proposed plan:/)).toBeTruthy()
  expect(screen.getByText('yes')).toBeTruthy()
  expect(screen.getByRole('button', { name: /1 actividad/ })).toBeTruthy()
})

test('a task without a development shows the message of the API', async () => {
  replies['GET /api/tasks/SCRUM-99/development'] = { status: 404, body: { detail: 'SCRUM-99 has no development' } }

  replies['POST /api/tasks/SCRUM-99/development'] = {
    status: 202,
    body: development({ task_key: 'SCRUM-99', status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-99')

  expect((await screen.findByRole('alert')).textContent).toContain('SCRUM-99 has no development')
  expect(sent('GET /api/tasks/SCRUM-99/development')).toHaveLength(1)
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar desarrollo de SCRUM-99' }))
  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
})

test('the page stops asking once the step ends', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  replies['GET /api/tasks/SCRUM-25/development'] = [
    { body: development({ status: 'running', question: null }) },
    {
      body: development({
        status: 'finished',
        question: null,
        outcome: 'completed',
        summary: 'The plan and the code were approved.',
      }),
    },
  ]

  renderAt('/tasks/SCRUM-25')
  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
  await vi.advanceTimersByTimeAsync(2000)
  expect(await screen.findByText('The plan and the code were approved.')).toBeTruthy()
  await vi.advanceTimersByTimeAsync(6000)

  expect(sent('GET /api/tasks/SCRUM-25/development')).toHaveLength(2)
})

const LANGUAGE = {
  header: 'Language',
  question: 'Which language?',
  multi_select: false,
  options: [
    { label: 'Python', description: 'A script.' },
    { label: 'Go', description: 'A binary.' },
  ],
}
const NAMES = { header: 'Names', question: 'Which names?', multi_select: false, options: [] }
const TESTS = {
  header: 'Tests',
  question: 'Which checks?',
  multi_select: true,
  options: [
    { label: 'Unit', description: 'Fast.' },
    { label: 'End to end', description: 'Slow.' },
  ],
}

function asking(questions: Development['questions'], changes: Partial<Development> = {}) {
  return development({ question: DEVELOPER_ASKS, questions, ...changes })
}

test('the questions of the Developer are answered with options and «No sé»', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: asking([LANGUAGE, NAMES]) }
  replies['POST /api/tasks/SCRUM-25/development/answer'] = {
    status: 202,
    body: development({ status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  expect(await screen.findByText('El Developer necesita tus respuestas para seguir.')).toBeTruthy()
  expect(screen.queryByText(DEVELOPER_ASKS)).toBeNull()
  expect(screen.getAllByText('El Developer decide y deja escrito el supuesto.')).toHaveLength(2)
  fireEvent.click(screen.getByRole('radio', { name: /^Python/ }))
  fireEvent.click(screen.getByRole('checkbox', { name: /^No sé/ }))
  fireEvent.click(screen.getByRole('button', { name: 'Enviar respuestas' }))

  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/answer')[0].body).toEqual({
    answers: [
      { selected: ['Python'], other: '', unknown: false },
      { selected: [], other: '', unknown: true },
    ],
  })
})

test('a question without options is answered by writing', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: asking([NAMES]) }
  replies['POST /api/tasks/SCRUM-25/development/answer'] = {
    status: 202,
    body: development({ status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  const field = await screen.findByLabelText('Tu respuesta: Which names?')
  expect(screen.queryByRole('radio')).toBeNull()
  expect(screen.queryByText('Otra respuesta')).toBeNull()
  expect(screen.getByRole('checkbox', { name: /^No sé/ })).toBeTruthy()
  fireEvent.change(field, { target: { value: 'snake_case' } })
  fireEvent.click(screen.getByRole('button', { name: 'Enviar respuesta' }))

  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/answer')[0].body).toEqual({
    answers: [{ selected: [], other: 'snake_case', unknown: false }],
  })
})

test('a multiple-choice question keeps the options in their order', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: asking([TESTS]) }
  replies['POST /api/tasks/SCRUM-25/development/answer'] = {
    status: 202,
    body: development({ status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  expect(await screen.findByText('Puedes elegir varias.')).toBeTruthy()
  fireEvent.click(screen.getByRole('checkbox', { name: /^End to end/ }))
  fireEvent.click(screen.getByRole('checkbox', { name: /^Unit/ }))
  fireEvent.click(screen.getByRole('button', { name: 'Enviar respuesta' }))

  expect(await screen.findByText(/El Developer está trabajando/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/answer')[0].body).toEqual({
    answers: [{ selected: ['Unit', 'End to end'], other: '', unknown: false }],
  })
})

test('a question left unanswered is pointed out and nothing is sent', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: asking([LANGUAGE]) }

  renderAt('/tasks/SCRUM-25')
  fireEvent.click(await screen.findByRole('button', { name: 'Enviar respuesta' }))

  expect(screen.getByText('Elige una opción, escribe otra respuesta o marca «No sé».')).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/answer')).toHaveLength(0)
})

test('an answer the API rejects shows its message and keeps the choices', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: asking([LANGUAGE]) }
  replies['POST /api/tasks/SCRUM-25/development/answer'] = {
    status: 422,
    body: { detail: 'Send one answer per question (1), in order' },
  }

  renderAt('/tasks/SCRUM-25')
  fireEvent.click(await screen.findByRole('radio', { name: /^Python/ }))
  fireEvent.click(screen.getByRole('button', { name: 'Enviar respuesta' }))

  expect(await screen.findByText(/Send one answer per question/)).toBeTruthy()
  expect((screen.getByRole('radio', { name: /^Python/ }) as HTMLInputElement).checked).toBe(true)
})

test('abandoning from the questions asks for confirmation first', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: asking([LANGUAGE]) }
  replies['POST /api/tasks/SCRUM-25/development/abandon'] = {
    body: development({ status: 'abandoned', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  expect(await screen.findByRole('radio', { name: /^Python/ })).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Abandonar' }))
  expect(screen.getByText(/¿Abandonar el desarrollo de SCRUM-25\?/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/abandon')).toHaveLength(0)
  fireEvent.click(screen.getByRole('button', { name: 'Sí, abandonar' }))

  expect(await screen.findByText(/Se abandonó este desarrollo/)).toBeTruthy()
  expect(sent('POST /api/tasks/SCRUM-25/development/abandon')).toHaveLength(1)
})

test('answered questions show each question with its answer', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development({ status: 'running', question: null }) }
  const history: DevelopmentEvent[] = [
    { kind: 'run', title: 'plan', detail: '' },
    { kind: 'question', title: '', detail: DEVELOPER_ASKS },
    { kind: 'answer', title: '', detail: 'Q: Which language?\nA: Python\n\nQ: Which names?\nA: No sé' },
    { kind: 'run', title: 'plan', detail: '' },
  ]

  renderAt('/tasks/SCRUM-25')
  await screen.findByText(/El Developer está trabajando/)
  history.forEach((event, position) => FakeEventSource.streams[0].send(position, event))

  expect(screen.getByText('El Developer necesita tus respuestas para seguir.')).toBeTruthy()
  expect(screen.queryByText(DEVELOPER_ASKS)).toBeNull()
  expect(screen.getByText('Which language?').tagName).toBe('DT')
  expect(screen.getByText('Python').tagName).toBe('DD')
  expect(screen.getByText('No sé').tagName).toBe('DD')
})

test('new questions that arrive while the page waits start a fresh form', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = [
    { body: asking([NAMES]) },
    { body: asking([LANGUAGE, NAMES, TESTS]) },
  ]

  renderAt('/tasks/SCRUM-25')
  fireEvent.change(await screen.findByLabelText('Tu respuesta: Which names?'), { target: { value: 'snake_case' } })
  act(() => focusManager.setFocused(false))
  act(() => focusManager.setFocused(true))

  expect(await screen.findByRole('radio', { name: /^Python/ })).toBeTruthy()
  expect((screen.getByLabelText('Tu respuesta: Which names?') as HTMLTextAreaElement).value).toBe('')
})

test('the questions of another machine are listed without a form', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: asking([LANGUAGE], { mine: false }) }

  renderAt('/tasks/SCRUM-25')

  expect(await screen.findByText(/Which language\?/)).toBeTruthy()
  expect(screen.getByText('Language')).toBeTruthy()
  expect(screen.queryByRole('button', { name: /Enviar respuesta/ })).toBeNull()
  expect(screen.getByText('La respuesta se da desde la máquina donde corre este desarrollo.')).toBeTruthy()
})

test('without a planned sprint the start leads to the sprint planning', async () => {
  replies['GET /api/tasks'] = { body: [] }
  replies['GET /api/tasks/sprint'] = { body: { number: null, tasks: [] } }

  renderAt('/tasks')

  expect((await screen.findByRole('link', { name: 'Ir a Sprint planning' })).getAttribute('href')).toBe('/planning')
  expect(screen.getByText('Primero, el sprint planning')).toBeTruthy()
  expect(screen.queryByLabelText('Key de la tarea')).toBeNull()
})

test('with a planned sprint the start form is shown', async () => {
  replies['GET /api/tasks'] = { body: [] }

  renderAt('/tasks')

  expect(await screen.findByLabelText('Key de la tarea')).toBeTruthy()
  expect(screen.queryByRole('link', { name: 'Ir a Sprint planning' })).toBeNull()
})

test('if the sprint cannot be read the start form is still shown', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  replies['GET /api/tasks'] = { body: [] }
  replies['GET /api/tasks/sprint'] = { status: 500, body: { detail: 'boom' } }

  renderAt('/tasks')
  await vi.advanceTimersByTimeAsync(3500)

  expect(sent('GET /api/tasks/sprint')).toHaveLength(3)
  expect(screen.getByLabelText('Key de la tarea')).toBeTruthy()
  expect(screen.queryByRole('link', { name: 'Ir a Sprint planning' })).toBeNull()
})

test('a task outside the sprint shows the message of the API', async () => {
  replies['GET /api/tasks'] = { body: [] }
  replies['POST /api/tasks/SCRUM-99/development'] = {
    status: 409,
    body: { detail: 'SCRUM-99 is not a task of sprint 1' },
  }

  renderAt('/tasks')
  fireEvent.change(screen.getByLabelText('Key de la tarea'), { target: { value: 'SCRUM-99' } })
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar desarrollo' }))

  expect((await screen.findByRole('alert')).textContent).toContain('SCRUM-99 is not a task of sprint 1')
})
