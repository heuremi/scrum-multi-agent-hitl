import { useState } from 'react'
import type { Turn } from './model/agenda'
import type { Planning } from './model/planning'

/** Earlier questions and answers of a planning; the API keeps only the current question. */
export type PlanningHistory = {
  turns: Turn[]
  /** True when this browser did not see the planning from its start. */
  partial: boolean
  answered: (question: string, answer: string) => void
  retried: () => void
}

// Kept in this browser until the API stores the history; when it does, only this file changes.
export function usePlanningHistory(planning: Planning): PlanningHistory {
  const [stored, setStored] = useState<Stored>(() => read(planning.id))

  function save(turns: Turn[]) {
    const next = { ...stored, turns }
    setStored(next)
    write(planning.id, next)
  }

  return {
    ...stored,
    answered(question, answer) {
      save([...stored.turns, { question, answer }])
    },
    retried() {
      save([...stored.turns, { question: '', stopped: true }])
    },
  }
}

export function startPlanningHistory(planningId: string) {
  write(planningId, { turns: [], partial: false })
}

type Stored = { turns: Turn[]; partial: boolean }

const storageKey = (planningId: string) => `planning-turns:${planningId}`

function read(planningId: string): Stored {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey(planningId)) ?? 'null')
    if (stored && Array.isArray(stored.turns)) {
      return { turns: stored.turns, partial: Boolean(stored.partial) }
    }
  } catch {
    return { turns: [], partial: true }
  }
  const fresh = { turns: [], partial: true }
  write(planningId, fresh)
  return fresh
}

function write(planningId: string, stored: Stored) {
  try {
    localStorage.setItem(storageKey(planningId), JSON.stringify(stored))
  } catch {
    return
  }
}
