import { expect, test } from 'vitest'
import { asksApproval, DEVELOPER_ASKS } from './status'

// The questions as the API writes them.
const PLAN = 'Proposed plan:\n1. Add sumar(a, b).\n\nReply "yes" to approve, or describe the changes you want.'
const CODE =
  'The developer finished implementing. Its summary:\nDone.\n\nReply "yes" to approve, or describe the changes you want.'
const BRANCH =
  'The repository is ready on branch feat/SCRUM-25.\nThe developer says:\nok\n\nReply "yes" to continue with this branch, or describe the changes you want.'
const URL = "The working directory /w is empty. Reply with the URL of the project's repository to clone it there."
const PULL_REQUEST =
  'The pull request is open: https://github.com/acme/app/pull/7\n\nAnother member of the team has to review it in GitHub and, if they approve it, merge it. Reply when it has been reviewed, and the Developer will check it.'

test('the plan, the code and the branch ask for an approval', () => {
  expect(asksApproval(PLAN)).toBe(true)
  expect(asksApproval(CODE)).toBe(true)
  expect(asksApproval(BRANCH)).toBe(true)
})

test('other pauses and no question do not', () => {
  expect(asksApproval(URL)).toBe(false)
  expect(asksApproval(PULL_REQUEST)).toBe(false)
  expect(asksApproval(DEVELOPER_ASKS)).toBe(false)
  expect(asksApproval(null)).toBe(false)
})
