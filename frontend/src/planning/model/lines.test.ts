import { describe, expect, test } from 'vitest'
import { linesUntilBlank, pointedAfter, readTasks } from './lines'

describe('linesUntilBlank', () => {
  test('stops at the first blank line', () => {
    expect(linesUntilBlank('- A\n- B\n\n- C')).toEqual(['- A', '- B'])
  })

  test('keeps every line when there is no blank one', () => {
    expect(linesUntilBlank('- A\n- B')).toEqual(['- A', '- B'])
  })
})

describe('pointedAfter', () => {
  const body = [
    'In the sprint (5.5 of 20 points):',
    '- A-1 Login: Google: 2.5 points (was 2)',
    '- A-2 Registro: 3 points (estimated now)',
    '- A-3 Perfil: 1 points (moved)',
    '',
    '- A-4 After the blank line: 8 points',
  ].join('\n')

  test('reads the stories under a heading until the blank line, with titles that have colons', () => {
    expect(pointedAfter(body, /^In the sprint \(.*\):\n/m)).toEqual([
      { key: 'A-1', title: 'Login: Google', points: 2.5, change: 'antes 2' },
      { key: 'A-2', title: 'Registro', points: 3, change: 'estimada ahora' },
      { key: 'A-3', title: 'Perfil', points: 1, change: 'moved' },
    ])
  })

  test('reads nothing when the heading is missing', () => {
    expect(pointedAfter(body, /^Stay in the backlog:\n/m)).toEqual([])
  })
})

describe('readTasks', () => {
  test('keeps parentheses in the summary and reads description and criteria', () => {
    const text = ['1. Add login with Google (OAuth) (2.5 h)', '   Uses the existing client.', '   - Returns 200'].join('\n')
    expect(readTasks(text)).toEqual([
      { summary: 'Add login with Google (OAuth)', hours: 2.5, description: 'Uses the existing client.', criteria: ['Returns 200'] },
    ])
  })

  test('joins a description that spans lines, and starts a new task on each number', () => {
    const text = ['1. First (3 h)', '   Line one.', 'Line two.', '2. Second (1 h)'].join('\n')
    expect(readTasks(text)).toEqual([
      { summary: 'First', hours: 3, description: 'Line one.\nLine two.', criteria: [] },
      { summary: 'Second', hours: 1, description: '', criteria: [] },
    ])
  })

  test('ignores text before the first task', () => {
    expect(readTasks('Some preface\n1. Only (2 h)')).toEqual([{ summary: 'Only', hours: 2, description: '', criteria: [] }])
  })
})
