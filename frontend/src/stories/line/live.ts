import type { ReplyAction } from '../../ui/ReplyForm'
import type { RunHistory } from '../history'
import type { Backlog, StoryRun } from '../model/backlog'
import type { Progress } from '../model/progress'

/** A backlog with its run: what the API sends, where the run is, and what this browser remembers of it. */
export type Live = { backlog: Backlog; run: StoryRun; progress: Progress; history: RunHistory }

export type OnHint = (action: ReplyAction | null) => void
