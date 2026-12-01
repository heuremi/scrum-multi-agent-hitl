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

test('the survey mockup has its own address but no menu link', async () => {
  // jsdom has no modal dialogs.
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
    this.removeAttribute('open')
  }
  renderAt('/encuesta')

  expect((await screen.findByRole('heading', { level: 1 }, loaded)).textContent).toBe('Encuesta de la sesión')
  expect(screen.getAllByRole('link').map((link) => link.getAttribute('href'))).not.toContain('/encuesta')
})

test('an unknown address opens the user stories', async () => {
  renderAt('/nothing-here')

  expect((await screen.findByRole('heading', {}, loaded)).textContent).toBe('Historias de usuario')
})
