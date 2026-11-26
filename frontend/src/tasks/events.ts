import { useEffect, useEffectEvent, useState } from 'react'

export type AgentEvent = { kind: 'text' | 'tool' | 'error'; title: string; detail: string }

export type Step = { start: number; question?: string; answer?: string; stopped?: boolean }

type History = { steps: Step[]; partial: boolean }

export function useDevelopmentEvents(
  key: string,
  enabled: boolean,
  status: string,
  onEnd: (eventCount: number) => void,
) {
  const [events, setEvents] = useState<AgentEvent[]>([])
  const ended = useEffectEvent(onEnd)

  useEffect(() => {
    if (!enabled || typeof EventSource === 'undefined') {
      return
    }
    const source = new EventSource(`/api/tasks/${encodeURIComponent(key)}/development/events`)
    let received = 0
    source.onmessage = (message) => {
      const position = Number(message.lastEventId)
      const event = JSON.parse(message.data) as AgentEvent
      received = Math.max(received, position + 1)
      setEvents((current) => {
        if (position === 0 && current.length > 0 && !sameEvent(current[0], event)) {
          return [event]
        }
        return position === current.length ? [...current, event] : current
      })
    }
    source.addEventListener('end', () => {
      source.close()
      ended(received)
    })
    return () => source.close()
  }, [key, enabled, status])

  return events
}

function sameEvent(a: AgentEvent, b: AgentEvent) {
  return a.kind === b.kind && a.title === b.title && a.detail === b.detail
}

export function useSteps(developmentId: string) {
  const [history, setHistory] = useState<History>(() => readHistory(developmentId))

  function save(steps: Step[]) {
    const next = { ...history, steps }
    setHistory(next)
    writeHistory(developmentId, next)
  }

  const { steps } = history
  const last = steps[steps.length - 1]
  return {
    ...history,
    answered(question: string, answer: string, eventCount: number) {
      save([...steps.slice(0, -1), { ...last, question, answer }, { start: Math.max(eventCount, last.start) }])
    },
    retried(eventCount: number) {
      save([...steps.slice(0, -1), { ...last, stopped: true }, { start: Math.max(eventCount, last.start) }])
    },
    align(eventCount: number) {
      setHistory((current) => {
        if (current.steps.every((step) => step.start <= eventCount)) {
          return current
        }
        const next = { ...current, steps: current.steps.map((step) => ({ ...step, start: 0 })) }
        writeHistory(developmentId, next)
        return next
      })
    },
  }
}

export function startHistory(developmentId: string) {
  writeHistory(developmentId, { steps: [{ start: 0 }], partial: false })
}

const storageKey = (developmentId: string) => `development-steps:${developmentId}`

function readHistory(developmentId: string): History {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey(developmentId)) ?? 'null')
    if (stored && Array.isArray(stored.steps) && stored.steps.length) {
      return { steps: stored.steps, partial: Boolean(stored.partial) }
    }
  } catch {
    return { steps: [{ start: 0 }], partial: true }
  }
  const history = { steps: [{ start: 0 }], partial: true }
  writeHistory(developmentId, history)
  return history
}

function writeHistory(developmentId: string, history: History) {
  try {
    localStorage.setItem(storageKey(developmentId), JSON.stringify(history))
  } catch {
    return
  }
}
