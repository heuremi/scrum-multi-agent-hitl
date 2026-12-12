import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, api, unwrap } from '../api/client'
import { startRunHistory } from './history'
import { isRunning, type Answer, type Backlog, type StoryRun } from './model/backlog'

export const POLL_MS = 2000

const backlogKey = ['backlog']

function retry(failures: number, error: Error) {
  return !(error instanceof ApiError && error.status < 500) && failures < 2
}

/** The backlog with its current run; a 404 means it was never generated. */
export function useBacklog() {
  return useQuery({
    queryKey: backlogKey,
    queryFn: async () => unwrap(await api.GET('/api/backlog')),
    refetchInterval: (query) => (isRunning(query.state.data?.run) ? POLL_MS : false),
    retry,
  })
}

function useSaveRun() {
  const queryClient = useQueryClient()
  return (run: StoryRun) => {
    queryClient.setQueryData<Backlog>(backlogKey, (backlog) => (backlog ? { ...backlog, run } : backlog))
    void queryClient.invalidateQueries({ queryKey: backlogKey })
  }
}

/** The pasted text, or a PDF in base64 whose text the API reads as the context. */
export type GenerateBody = { instruction: string; context: string } | { instruction: string; document: string }

export function useGenerate() {
  const save = useSaveRun()
  return useMutation({
    mutationFn: async (body: GenerateBody) =>
      unwrap(await api.POST('/api/backlog', { body })),
    onSuccess: (run) => {
      startRunHistory(run.id)
      save(run)
    },
  })
}

/** Asks the PO for one new story; the request is already trimmed. */
export function useAddStory() {
  const save = useSaveRun()
  return useMutation({
    mutationFn: async (request: string) => unwrap(await api.POST('/api/backlog/stories', { body: { request } })),
    onSuccess: (run) => {
      startRunHistory(run.id)
      save(run)
    },
  })
}

/** A text reply (the Product Goal or a story review), or one answer per question asked with options. */
export type Reply = { answer: string } | { answers: Answer[] }

export function useAnswer() {
  const save = useSaveRun()
  return useMutation({
    mutationFn: async (body: Reply) => unwrap(await api.POST('/api/backlog/run/answer', { body })),
    onSuccess: save,
  })
}

export function useRetry() {
  const save = useSaveRun()
  return useMutation({
    mutationFn: async () => unwrap(await api.POST('/api/backlog/run/retry')),
    onSuccess: save,
  })
}

export function useAbandon() {
  const save = useSaveRun()
  return useMutation({
    mutationFn: async () => unwrap(await api.POST('/api/backlog/run/abandon')),
    onSuccess: save,
  })
}
