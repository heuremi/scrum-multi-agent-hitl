import { onlineManager, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import ConnectionsPage from './ConnectionsPage'
import type { Connection } from './model/connections'
import { GITHUB_MISSING, GITHUB_OK, JIRA_FAILED, JIRA_OK } from './model/connections.fixture'

type Reply = { status?: number; body: unknown }

const ROUTE = 'GET /api/connections'

let replies: Reply[]
let requests: string[]
/** While set, the API does not answer: lets a test look at the page during a check. */
let hold: Promise<void> | null

beforeEach(() => {
  replies = []
  requests = []
  hold = null
  vi.stubGlobal('fetch', async (request: Request) => {
    requests.push(`${request.method} ${new URL(request.url).pathname}`)
    await hold
    const reply = replies.length > 1 ? replies.shift()! : replies[0]
    return new Response(JSON.stringify(reply.body), {
      status: reply.status ?? 200,
      headers: { 'Content-Type': 'application/json' },
    })
  })
})

afterEach(() => {
  onlineManager.setOnline(true)
  vi.unstubAllGlobals()
})

function answers(...checks: Connection[][]) {
  replies = checks.map((body) => ({ body }))
}

function renderPage() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ConnectionsPage />
    </QueryClientProvider>,
  )
}

async function rowOf(name: string) {
  return (await screen.findByRole('heading', { name })).closest('li')!
}

const retryButton = () => screen.getByRole('button', { name: 'Probar de nuevo' })

function holdTheApi() {
  let release = () => {}
  hold = new Promise((resolve) => {
    release = resolve
  })
  return release
}

test('each connection shows its sign and who uses it', async () => {
  answers([JIRA_OK, GITHUB_OK])
  renderPage()

  const jira = await rowOf('Jira')
  expect(within(jira).getByText('Conectado')).toBeTruthy()
  expect(within(jira).getByText('Product Owner:')).toBeTruthy()
  expect(within(await rowOf('GitHub')).getByText('Conectado')).toBeTruthy()
  expect(requests).toEqual([ROUTE])
})

test('a connected connection has nothing to review', async () => {
  answers([JIRA_OK, GITHUB_OK])
  renderPage()

  const jira = await rowOf('Jira')
  expect(within(jira).queryByText(/Revisa/)).toBeNull()
  expect(within(jira).queryByText('JIRA_API_TOKEN')).toBeNull()
})

test('a failed connection shows the reason as the API wrote it and the settings to review', async () => {
  answers([JIRA_FAILED, GITHUB_OK])
  renderPage()

  const jira = await rowOf('Jira')
  expect(within(jira).getByText('Con error')).toBeTruthy()
  expect(within(jira).getByText(JIRA_FAILED.reason)).toBeTruthy()
  for (const setting of ['JIRA_EMAIL', 'JIRA_API_TOKEN', 'JIRA_SITE', 'JIRA_PROJECT_KEY']) {
    expect(within(jira).getByText(setting)).toBeTruthy()
  }
})

test('a connection without settings says what is missing and what happens meanwhile', async () => {
  answers([JIRA_OK, GITHUB_MISSING])
  renderPage()

  const github = await rowOf('GitHub')
  expect(within(github).getByText('Sin configurar')).toBeTruthy()
  expect(within(github).getByText('GITHUB_PAT is not set in .env.')).toBeTruthy()
  expect(within(github).getByText(/planifica solo con el texto de la tarea/)).toBeTruthy()
})

test('a connection without settings asks to add them, and a failed one to review them', async () => {
  answers([JIRA_FAILED, GITHUB_MISSING])
  renderPage()

  const github = await rowOf('GitHub')
  expect(within(github).getByText(/Agrega/)).toBeTruthy()
  expect(within(github).queryByText(/Revisa/)).toBeNull()
  const jira = await rowOf('Jira')
  expect(within(jira).getByText(/Revisa/)).toBeTruthy()
  expect(within(jira).queryByText(/Agrega/)).toBeNull()
})

test('a connection the frontend does not know still shows its state and reason', async () => {
  answers([{ id: 'postgres', name: 'Postgres', state: 'failed', reason: 'connection refused' }])
  renderPage()

  const row = await rowOf('Postgres')
  expect(within(row).getByText('Con error')).toBeTruthy()
  expect(within(row).getByText('connection refused')).toBeTruthy()
})

test('while the first check runs it says so and the button waits', async () => {
  answers([JIRA_OK, GITHUB_OK])
  renderPage()

  expect(screen.getByRole('status').textContent).toBe('Probando las conexiones…')
  expect(retryButton()).toHaveProperty('disabled', true)

  await rowOf('Jira')
  expect(screen.getByRole('status').textContent).toMatch(/^Última prueba: \d{1,2}:\d{2}/)
  expect(retryButton()).toHaveProperty('disabled', false)
})

test('«Probar de nuevo» checks again and shows no old state meanwhile', async () => {
  answers([JIRA_FAILED, GITHUB_OK], [JIRA_OK, GITHUB_OK])
  renderPage()
  const jira = await rowOf('Jira')
  const release = holdTheApi()

  fireEvent.click(retryButton())

  expect(await within(jira).findByText('Probando…')).toBeTruthy()
  expect(within(jira).queryByText(JIRA_FAILED.reason)).toBeNull()
  expect(retryButton()).toHaveProperty('disabled', true)

  release()

  expect(await within(jira).findByText('Conectado')).toBeTruthy()
  expect(requests).toEqual([ROUTE, ROUTE])
})

test('«Probar de nuevo» checks again even when the browser believes it has no network', async () => {
  answers([JIRA_OK, GITHUB_OK])
  renderPage()
  await rowOf('Jira')
  onlineManager.setOnline(false)

  fireEvent.click(retryButton())

  await waitFor(() => expect(requests).toEqual([ROUTE, ROUTE]))
})

test('when the API does not answer it says so, and a new check recovers', async () => {
  replies = [{ status: 500, body: { detail: 'The API broke' } }, { body: [JIRA_OK, GITHUB_OK] }]
  renderPage()

  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe(
    'No se pudieron probar las conexiones: revisa que la API esté en marcha y prueba de nuevo. The API broke',
  )
  expect(screen.queryByRole('heading', { name: 'Jira' })).toBeNull()

  fireEvent.click(retryButton())

  expect(within(await rowOf('Jira')).getByText('Conectado')).toBeTruthy()
  expect(screen.queryByRole('alert')).toBeNull()
})
