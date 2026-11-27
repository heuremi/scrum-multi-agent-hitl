import type { ReplyAction } from '../../ui/ReplyForm'
import type { PlanningHistory } from '../history'
import type { Agenda } from '../model/agenda'
import type { Sprint } from '../model/planning'

/** A planning that has started: the sprint, where its agenda is, and what this browser remembers. */
export type Live = { sprint: Sprint; agenda: Agenda; history: PlanningHistory }

export type OnHint = (action: ReplyAction | null) => void
