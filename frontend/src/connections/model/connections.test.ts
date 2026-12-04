import { expect, test } from 'vitest'
import { badgeOf, guideOf, menuNote, type Connection } from './connections'
import { GITHUB_FAILED, GITHUB_MISSING, GITHUB_OK, JIRA_FAILED, JIRA_OK } from './connections.fixture'

test('each state has its sign', () => {
  expect(badgeOf(JIRA_OK)).toEqual({ tone: 'completed', label: 'Conectado' })
  expect(badgeOf(GITHUB_MISSING)).toEqual({ tone: 'pending', label: 'Sin configurar' })
  expect(badgeOf(JIRA_FAILED)).toEqual({ tone: 'failed', label: 'Con error' })
})

test('while it is checked again, a connection shows no old state', () => {
  expect(badgeOf(JIRA_FAILED, true)).toEqual({ tone: 'running', label: 'Probando…' })
})

/** A check that ended with these connections. */
const checked = (data: Connection[]) => ({ data, isFetching: false, isError: false })

test('the menu says nothing when every connection works', () => {
  expect(menuNote(checked([JIRA_OK, GITHUB_OK]))).toBeNull()
})

test('the menu counts the connections with an error before the ones without settings', () => {
  expect(menuNote(checked([JIRA_FAILED, GITHUB_MISSING]))).toEqual({ text: '1 con error', failed: true })
  expect(menuNote(checked([JIRA_FAILED, GITHUB_FAILED]))).toEqual({ text: '2 con error', failed: true })
})

test('the menu tells a connection without settings apart from an error', () => {
  expect(menuNote(checked([JIRA_OK, GITHUB_MISSING]))).toEqual({ text: '1 sin configurar', failed: false })
})

test('while a check runs, the menu says so and keeps no old warning', () => {
  expect(menuNote({ data: undefined, isFetching: true, isError: false })).toEqual({ text: 'probando…', failed: false })
  expect(menuNote({ data: [JIRA_FAILED, GITHUB_OK], isFetching: true, isError: false })).toEqual({
    text: 'probando…',
    failed: false,
  })
})

test('when the check itself failed, the menu says the connections were not checked', () => {
  expect(menuNote({ data: undefined, isFetching: false, isError: true })).toEqual({ text: 'sin probar', failed: false })
  expect(menuNote({ data: [JIRA_FAILED, GITHUB_OK], isFetching: false, isError: true })).toEqual({
    text: 'sin probar',
    failed: false,
  })
})

test('each known connection says which settings to review', () => {
  expect(guideOf('jira')?.settings).toEqual(['JIRA_EMAIL', 'JIRA_API_TOKEN', 'JIRA_SITE', 'JIRA_PROJECT_KEY'])
  expect(guideOf('github')?.settings).toEqual(['GITHUB_PAT'])
})

test('a connection the frontend does not know has no guide', () => {
  expect(guideOf('postgres')).toBeNull()
})
