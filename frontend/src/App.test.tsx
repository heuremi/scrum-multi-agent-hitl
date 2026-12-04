import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App.tsx'
import type { Connection } from './connections/model/connections'
import { GITHUB_MISSING, GITHUB_OK, JIRA_FAILED, JIRA_OK } from './connections/model/connections.fixture'

// Each screen loads on its own, which can take more than the default second in a busy test run.
const loaded = { timeout: 5000 }

function renderAt(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

/** While set, the API does not answer: lets a test look at the menu during a check. */
let hold: Promise<void> | null = null

afterEach(() => {
  hold = null
  vi.unstubAllGlobals()
})

/** The API answers the connections with the given ones, or with an error when there are none. */
function stubConnections(connections?: Connection[]) {
  vi.stubGlobal('fetch', async (request: Request) => {
    await hold
    const known = connections && new URL(request.url).pathname === '/api/connections'
    return new Response(JSON.stringify(known ? connections : { detail: 'The API broke' }), {
      status: known ? 200 : 500,
      headers: { 'Content-Type': 'application/json' },
    })
  })
}

const connectionsLink = () => screen.getByRole('link', { name: /Conexiones/ })

test('the menu leads to the three flows and to the connections', async () => {
  stubConnections([JIRA_OK, GITHUB_OK])
  renderAt('/planning')

  expect((await screen.findByRole('heading', {}, loaded)).textContent).toBe('Sprint planning')
  await waitFor(() => expect(connectionsLink().textContent).toBe('Conexiones'))
  const links = screen.getAllByRole('link').map((link) => [link.textContent, link.getAttribute('href')])
  expect(links).toEqual([
    ['Historias de usuario', '/stories'],
    ['Sprint planning', '/planning'],
    ['Desarrollo de tareas', '/tasks'],
    ['Conexiones', '/connections'],
  ])
})

test('an unknown address opens the user stories', async () => {
  renderAt('/nothing-here')

  expect((await screen.findByRole('heading', {}, loaded)).textContent).toBe('Historias de usuario')
})

test('the connections address opens the connections', async () => {
  stubConnections([JIRA_OK, GITHUB_OK])
  renderAt('/connections')

  expect(await screen.findByRole('heading', { name: 'Conexiones' }, loaded)).toBeTruthy()
})

test('the connections link warns when a connection fails', async () => {
  stubConnections([JIRA_FAILED, GITHUB_MISSING])
  renderAt('/connections')

  expect(await within(connectionsLink()).findByText('1 con error')).toBeTruthy()
  expect(connectionsLink().classList.contains('nav__link--alert')).toBe(true)
})

test('the connections link tells missing settings apart from an error', async () => {
  stubConnections([JIRA_OK, GITHUB_MISSING])
  renderAt('/connections')

  expect(await within(connectionsLink()).findByText('1 sin configurar')).toBeTruthy()
  expect(connectionsLink().classList.contains('nav__link--alert')).toBe(false)
})

test('the connections link says nothing when every connection works', async () => {
  stubConnections([JIRA_OK, GITHUB_OK])
  renderAt('/connections')

  await screen.findByRole('heading', { name: 'Jira' }, loaded)
  expect(connectionsLink().textContent).toBe('Conexiones')
})

test('the connections link says the connections were not checked when the API does not answer', async () => {
  stubConnections()
  renderAt('/connections')

  await screen.findByRole('alert', {}, loaded)
  expect(within(connectionsLink()).getByText('sin probar')).toBeTruthy()
  expect(connectionsLink().classList.contains('nav__link--alert')).toBe(false)
})

test('while the connections are checked again, the link says so and drops the old warning', async () => {
  stubConnections([JIRA_FAILED, GITHUB_OK])
  renderAt('/connections')
  await within(connectionsLink()).findByText('1 con error', {}, loaded)
  let release = () => {}
  hold = new Promise((resolve) => {
    release = resolve
  })

  fireEvent.click(screen.getByRole('button', { name: 'Probar de nuevo' }))

  expect(await within(connectionsLink()).findByText('probando…')).toBeTruthy()
  expect(connectionsLink().classList.contains('nav__link--alert')).toBe(false)

  release()

  expect(await within(connectionsLink()).findByText('1 con error')).toBeTruthy()
})
