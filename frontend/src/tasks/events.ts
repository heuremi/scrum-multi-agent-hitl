import { useEffect, useState } from 'react'

export type AgentEvent = { kind: 'text' | 'tool' | 'error'; title: string; detail: string }

export type DevelopmentEvent =
  | AgentEvent
  | { kind: 'run' | 'question' | 'answer' | 'retry' | 'result'; title: string; detail: string }

export type Step = { activity: AgentEvent[]; question?: string; answer?: string; stopped?: boolean }

export function useDevelopmentEvents(key: string, enabled: boolean, status: string) {
  const [events, setEvents] = useState<DevelopmentEvent[]>([])

  useEffect(() => {
    if (!enabled || typeof EventSource === 'undefined') {
      return
    }
    const source = new EventSource(`/api/tasks/${encodeURIComponent(key)}/development/events`)
    source.onmessage = (message) => {
      const position = Number(message.lastEventId)
      const event = JSON.parse(message.data) as DevelopmentEvent
      setEvents((current) => {
        if (position === 0 && current.length > 0 && !sameEvent(current[0], event)) {
          return [event]
        }
        return position === current.length ? [...current, event] : current
      })
    }
    source.addEventListener('end', () => source.close())
    return () => source.close()
  }, [key, enabled, status])

  return events
}

function sameEvent(a: DevelopmentEvent, b: DevelopmentEvent) {
  return a.kind === b.kind && a.title === b.title && a.detail === b.detail
}

/** A question or a retry ends a step; the answer belongs to the step that asked. */
export function stepsOf(events: DevelopmentEvent[]): Step[] {
  const steps: Step[] = [{ activity: [] }]
  for (const event of events) {
    const step = steps[steps.length - 1]
    switch (event.kind) {
      case 'question':
        step.question = event.detail
        steps.push({ activity: [] })
        break
      case 'answer':
        if (steps.length > 1) {
          steps[steps.length - 2].answer = event.detail
        }
        break
      case 'retry':
        step.stopped = true
        steps.push({ activity: [] })
        break
      case 'text':
      case 'tool':
      case 'error':
        step.activity.push(event)
        break
    }
  }
  return steps
}
