import type { Step } from './question'

// The four topics of the ceremony, in the Scrum Guide's order, and the steps that belong to each.
export type Topic = 'why' | 'what' | 'how' | 'close'

export const TOPICS: { topic: Topic; label: string; title: string; ahead: string }[] = [
  {
    topic: 'why',
    label: 'Por qué',
    title: 'Objetivo del sprint',
    ahead: 'El Product Owner propone el objetivo del sprint.',
  },
  {
    topic: 'what',
    label: 'Qué',
    title: 'Historias del sprint',
    ahead: 'El Product Owner propone las historias y el Developer las estima según la capacidad.',
  },
  {
    topic: 'how',
    label: 'Cómo',
    title: 'Subtareas',
    ahead: 'El Developer divide cada historia del sprint en subtareas con sus horas.',
  },
  {
    topic: 'close',
    label: 'Cierre',
    title: 'Publicación en Jira',
    ahead: 'El Developer crea el sprint en Jira con sus historias y subtareas.',
  },
]

const TOPIC_OF: Record<Step, Topic> = {
  goal: 'why',
  candidates: 'what',
  estimate: 'what',
  tasks: 'how',
  publish: 'close',
}

export function topicOf(step: Step): Topic {
  return TOPIC_OF[step]
}
