import { useQuery } from '@tanstack/react-query'
import { api, unwrap } from '../api/client'

/** The API checks the connections for real on every request, so it is asked once when the app opens and then only on demand. */
export function useConnections() {
  return useQuery({
    queryKey: ['connections'],
    queryFn: async () => unwrap(await api.GET('/api/connections')),
    staleTime: Infinity,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    retry: false,
    // The API is on this machine: it is asked even when the browser believes it has no network.
    networkMode: 'always',
  })
}
