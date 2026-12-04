import type { Connection } from './connections'

/** Made-up answers of GET /api/connections; the reasons copy the shape of the API's real messages. */
export const JIRA_OK: Connection = { id: 'jira', name: 'Jira', state: 'connected', reason: '' }

export const GITHUB_OK: Connection = { id: 'github', name: 'GitHub', state: 'connected', reason: '' }

export const JIRA_FAILED: Connection = {
  id: 'jira',
  name: 'Jira',
  state: 'failed',
  reason: 'Could not reach Jira through the MCP server: Server returned an error response',
}

export const GITHUB_FAILED: Connection = {
  id: 'github',
  name: 'GitHub',
  state: 'failed',
  reason: 'Could not connect to GitHub through the MCP server with GITHUB_PAT: Server returned an error response',
}

export const GITHUB_MISSING: Connection = {
  id: 'github',
  name: 'GitHub',
  state: 'not_configured',
  reason: 'GITHUB_PAT is not set in .env.',
}
