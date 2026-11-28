import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { expect, test } from 'vitest'
import App from './App.tsx'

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

test('the menu leads to the three flows', async () => {
  renderAt('/planning')

  const links = screen.getAllByRole('link').map((link) => [link.textContent, link.getAttribute('href')])
  expect(links).toEqual([
    ['Historias de usuario', '/stories'],
    ['Sprint planning', '/planning'],
    ['Desarrollo de tareas', '/tasks'],
  ])
  expect((await screen.findByRole('heading', {}, loaded)).textContent).toBe('Sprint planning')
})

test('an unknown address opens the user stories', async () => {
  renderAt('/nothing-here')

  expect((await screen.findByRole('heading', {}, loaded)).textContent).toBe('Historias de usuario')
})
