import { useState } from 'react'
import type { Answer, Question, StoryRun } from './model/backlog'

/** A question the run asked and what the human answered, or a step that was cut and retried. */
export type Turn = {
  question: string
  questions?: Question[]
  answer?: string
  answers?: Answer[]
  stopped?: boolean
}

/** Earlier questions and answers of a run; the API keeps only the current question. */
export type RunHistory = {
  turns: Turn[]
  /** True when this browser did not see the run from its start. */
  partial: boolean
  answered: (turn: Turn) => void
  retried: () => void
}

// Kept in this browser until the API stores the history; when it does, only this file changes.
export function useRunHistory(run: StoryRun): RunHistory {
  const [stored, setStored] = useState<Stored>(() => read(run.id))

  function save(turns: Turn[]) {
    const next = { ...stored, turns }
    setStored(next)
    write(run.id, next)
  }

  return {
    ...stored,
    answered(turn) {
      save([...stored.turns, turn])
    },
    retried() {
      save([...stored.turns, { question: '', stopped: true }])
    },
  }
}

export function startRunHistory(runId: string) {
  write(runId, { turns: [], partial: false })
}

type Stored = { turns: Turn[]; partial: boolean }

const storageKey = (runId: string) => `story-run-turns:${runId}`

function read(runId: string): Stored {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey(runId)) ?? 'null')
    if (stored && Array.isArray(stored.turns)) {
      return { turns: stored.turns, partial: Boolean(stored.partial) }
    }
  } catch {
    return { turns: [], partial: true }
  }
  const fresh = { turns: [], partial: true }
  write(runId, fresh)
  return fresh
}

function write(runId: string, stored: Stored) {
  try {
    localStorage.setItem(storageKey(runId), JSON.stringify(stored))
  } catch {
    return
  }
}
