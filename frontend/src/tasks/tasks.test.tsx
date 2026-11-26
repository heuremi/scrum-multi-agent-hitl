import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import DevelopmentPage from './DevelopmentPage'
import type { Development } from './status'
import TasksPage from './TasksPage'

type Reply = { status?: number; body: unknown }

let replies: Record<string, Reply | Reply[]>
let requests: { route: string; body: unknown }[]

beforeEach(() => {
  replies = {}
  requests = []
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
    question: 'Proposed plan:\n1. Add sumar(a, b).\n\nReply "yes" to approve, or describe the changes you want.',
    outcome: null,
    summary: null,
    mine: true,
    ...changes,
  }
}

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
        development: development({ task_key: 'SCRUM-18', status: 'finished', question: null, outcome: 'completed' }),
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
  const finished = screen.getByRole('link', { name: 'SCRUM-18' })
  expect(finished.getAttribute('href')).toBe('/tasks/SCRUM-18')
  expect(within(finished.closest('tr')!).getByText('Completado')).toBeTruthy()
  expect(within(finished.closest('tr')!).getByText('Sí')).toBeTruthy()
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

test('answering sends the text and shows the Developer working again', async () => {
  replies['GET /api/tasks/SCRUM-25/development'] = { body: development() }
  replies['POST /api/tasks/SCRUM-25/development/answer'] = {
    status: 202,
    body: development({ status: 'running', question: null }),
  }

  renderAt('/tasks/SCRUM-25')
  expect(await screen.findByText(/Proposed plan:/)).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Tu respuesta'), { target: { value: 'yes' } })
  fireEvent.click(screen.getByRole('button', { name: 'Responder' }))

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
