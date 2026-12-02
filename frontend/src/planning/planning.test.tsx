import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { Planning, Sprint } from './model/planning'
import { QUESTIONS } from './model/questions.fixture'
import PlanningPage from './PlanningPage'

type Reply = { status?: number; body: unknown }

let replies: Record<string, Reply | Reply[]>

beforeEach(() => {
  replies = {}
  localStorage.clear()
  vi.stubGlobal('fetch', async (request: Request) => {
    const reply = nextReply(`${request.method} ${new URL(request.url).pathname}`)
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
  return { number: 1, tracker_id: null, sprint_backlog: {}, planning: planning(changes) }
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <PlanningPage />
    </QueryClientProvider>,
  )
}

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
