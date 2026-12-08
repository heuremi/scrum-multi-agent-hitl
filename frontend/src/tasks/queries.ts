import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, api, unwrap } from '../api/client'
import type { Answer } from '../ui/answers'
import { isRunning, type Development } from './status'

/** A text for a question asked as text, or one answer per question asked with options, in order. */
export type Reply = string | Answer[]

export const POLL_MS = 2000

const tasksKey = ['tasks']
const sprintKey = ['tasks', 'sprint']
const developmentKey = (key: string) => ['development', key]

function retry(failures: number, error: Error) {
  return !(error instanceof ApiError && error.status < 500) && failures < 2
}

export function useTasks() {
  return useQuery({
    queryKey: tasksKey,
    queryFn: async () => unwrap(await api.GET('/api/tasks')),
    refetchInterval: (query) => (query.state.data?.some((task) => isRunning(task.development)) ? POLL_MS : false),
    retry,
  })
}

/** The sprint whose tasks can be developed. */
export function useSprintInProgress() {
  return useQuery({
    queryKey: sprintKey,
    queryFn: async () => unwrap(await api.GET('/api/tasks/sprint')),
    retry,
  })
}

export function useDevelopment(key: string) {
  return useQuery({
    queryKey: developmentKey(key),
    queryFn: async () => unwrap(await api.GET('/api/tasks/{key}/development', { params: { path: { key } } })),
    refetchInterval: (query) => (query.state.data && isRunning(query.state.data) ? POLL_MS : false),
    retry,
  })
}

function useSaveDevelopment() {
  const queryClient = useQueryClient()
  return (key: string, development: Development) => {
    queryClient.setQueryData(developmentKey(key), development)
    void queryClient.invalidateQueries({ queryKey: tasksKey })
  }
}

export function useStartDevelopment() {
  const save = useSaveDevelopment()
  return useMutation({
    mutationFn: async (key: string) =>
      unwrap(await api.POST('/api/tasks/{key}/development', { params: { path: { key } } })),
    onSuccess: (development) => save(development.task_key, development),
  })
}

export function useAnswer(key: string) {
  const save = useSaveDevelopment()
  return useMutation({
    mutationFn: async (reply: Reply) =>
      unwrap(
        await api.POST('/api/tasks/{key}/development/answer', {
          params: { path: { key } },
          body: typeof reply === 'string' ? { answer: reply } : { answers: reply },
        }),
      ),
    onSuccess: (development) => save(key, development),
  })
}

export function useRetry(key: string) {
  const save = useSaveDevelopment()
  return useMutation({
    mutationFn: async () => unwrap(await api.POST('/api/tasks/{key}/development/retry', { params: { path: { key } } })),
    onSuccess: (development) => save(key, development),
  })
}

export function useAbandon(key: string) {
  const save = useSaveDevelopment()
  return useMutation({
    mutationFn: async () => unwrap(await api.POST('/api/tasks/{key}/development/abandon', { params: { path: { key } } })),
    onSuccess: (development) => save(key, development),
  })
}
