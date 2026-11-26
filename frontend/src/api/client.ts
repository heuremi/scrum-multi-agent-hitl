import createClient from 'openapi-fetch'
import type { paths } from './schema'

export const api = createClient<paths>({
  baseUrl: window.location.origin,
  fetch: (request) => fetch(request),
})

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

type Result<T> = { data?: T; error?: unknown; response: Response }

export function unwrap<T>({ data, error, response }: Result<T>): T {
  if (!response.ok) {
    throw new ApiError(detailOf(error) ?? '', response.status)
  }
  return data as T
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message || `La API respondió ${error.status} sin detalle. Si no está corriendo, iníciala con python main.py api.`
  }
  return 'No se pudo conectar con la API. Iníciala con python main.py api.'
}

function detailOf(error: unknown): string | undefined {
  if (!error || typeof error !== 'object' || !('detail' in error)) {
    return undefined
  }
  const { detail } = error
  if (typeof detail === 'string') {
    return detail
  }
  if (Array.isArray(detail)) {
    return detail.map((item) => (typeof item?.msg === 'string' ? item.msg : JSON.stringify(item))).join('\n')
  }
  return undefined
}
