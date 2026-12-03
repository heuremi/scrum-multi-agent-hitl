import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, api, unwrap } from '../api/client'
import type { Answer } from '../ui/answers'
import { startPlanningHistory } from './history'
import { isRunning, type Planning, type Sprint } from './model/planning'

export const POLL_MS = 2000

const sprintKey = ['sprint']

function retry(failures: number, error: Error) {
  return !(error instanceof ApiError && error.status < 500) && failures < 2
}

/** The current sprint with its planning; a 404 means no planning has started yet. */
export function useSprint() {
  return useQuery({
    queryKey: sprintKey,
    queryFn: async () => unwrap(await api.GET('/api/sprint')),
    refetchInterval: (query) => (query.state.data && isRunning(query.state.data.planning) ? POLL_MS : false),
    retry,
  })
}

function useSavePlanning() {
  const queryClient = useQueryClient()
  return (planning: Planning) => {
    queryClient.setQueryData<Sprint>(sprintKey, (sprint) =>
      sprint && sprint.number === planning.sprint_number ? { ...sprint, planning } : sprint,
    )
    void queryClient.invalidateQueries({ queryKey: sprintKey })
  }
}

export function useStartPlanning() {
  const save = useSavePlanning()
  return useMutation({
    mutationFn: async (body: { capacity: number; weeks: number }) =>
      unwrap(await api.POST('/api/sprint/planning', { body })),
    onSuccess: (planning) => {
      startPlanningHistory(planning.id)
      save(planning)
    },
  })
}

/** A text for a review, or one answer per question the Developer asked with options. */
export type Reply = string | Answer[]

export function useAnswer() {
  const save = useSavePlanning()
  return useMutation({
    mutationFn: async (reply: Reply) =>
      unwrap(
        await api.POST('/api/sprint/planning/answer', {
          body: typeof reply === 'string' ? { answer: reply } : { answers: reply },
        }),
      ),
    onSuccess: save,
  })
}

export function useRetry() {
  const save = useSavePlanning()
  return useMutation({
    mutationFn: async () => unwrap(await api.POST('/api/sprint/planning/retry')),
    onSuccess: save,
  })
}

export function useAbandon() {
  const save = useSavePlanning()
  return useMutation({
    mutationFn: async () => unwrap(await api.POST('/api/sprint/planning/abandon')),
    onSuccess: save,
  })
}
