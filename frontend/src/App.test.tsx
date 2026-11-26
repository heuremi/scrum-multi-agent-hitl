import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { expect, test } from 'vitest'
import App from './App.tsx'

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

test('the menu leads to the three flows', () => {
  renderAt('/planning')

  const links = screen.getAllByRole('link').map((link) => [link.textContent, link.getAttribute('href')])
  expect(links).toEqual([
    ['Historias de usuario', '/stories'],
    ['Sprint planning', '/planning'],
    ['Desarrollo de tareas', '/tasks'],
  ])
  expect(screen.getByRole('heading').textContent).toBe('Sprint planning')
})

test('an unknown address opens the user stories', () => {
  renderAt('/nothing-here')

  expect(screen.getByRole('heading').textContent).toBe('Historias de usuario')
})
