import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, api, unwrap } from '../api/client'
import type { Answered, SurveyFlow, Value } from './model'

/** The moment of a session the survey is answered at: for now, only its end. */
export const MOMENT = 'end'

const questionnaireKey = (flow: SurveyFlow) => ['survey', flow]
const responsesKey = (flow: SurveyFlow, sessionId: string) => ['survey', flow, 'sessions', sessionId]

function retry(failures: number, error: Error) {
  return !(error instanceof ApiError && error.status < 500) && failures < 2
}

/** The questionnaire of a flow; it does not change while the API runs. */
export function useQuestionnaire(flow: SurveyFlow) {
  return useQuery({
    queryKey: questionnaireKey(flow),
    queryFn: async () => unwrap(await api.GET('/api/survey/{flow}', { params: { path: { flow } } })),
    staleTime: Infinity,
    retry,
  })
}

/** The responses a session already has. */
export function useSurveyResponses(flow: SurveyFlow, sessionId: string, enabled = true) {
  return useQuery({
    queryKey: responsesKey(flow, sessionId),
    enabled,
    queryFn: async () =>
      unwrap(
        await api.GET('/api/survey/{flow}/sessions/{session_id}', {
          params: { path: { flow, session_id: sessionId } },
        }),
      ),
    retry,
  })
}

/** Saves the response of a session at its end; once saved it joins the session's responses. */
export function useSendSurvey(flow: SurveyFlow, sessionId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (answers: Record<string, Value>) =>
      unwrap(
        await api.POST('/api/survey/{flow}/sessions/{session_id}', {
          params: { path: { flow, session_id: sessionId } },
          body: { moment: MOMENT, answers },
        }),
      ),
    onSuccess: (saved) => {
      queryClient.setQueryData<Answered[]>(responsesKey(flow, sessionId), (responses = []) => [...responses, saved])
    },
  })
}
