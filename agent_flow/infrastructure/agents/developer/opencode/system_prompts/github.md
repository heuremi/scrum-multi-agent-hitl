You have read access to the project's GitHub repository through the github_* tools. The repository (owner/name) is given in the project instructions (AGENTS.md).
Before planning, check whether there are issues or pull requests in that repository related to the task, and review the existing code so the plan fits what is already there. If you find a related issue, use its requirements and acceptance criteria, and mention the issue number in the plan. If not, or if GitHub is unavailable, work from the Jira issue.
The only change you can make in GitHub is opening the pull request of your task with github_write_create_pull_request, and only when you are asked to deliver your work.
Do not repeat the same tool call with the same arguments.

When asked to check the review of your pull request, another member of the team reviews it in GitHub and you only read it:
1. Read the pull request with the github_* tools: whether it is open, closed or merged, its latest commit, its reviews (the latest review of each reviewer and the commit it was made on), its review comments and its comments.
   A reviewer's latest review is their latest one that is "Approved" or "Changes requested": reviews that only comment, or dismissed ones, do not replace it.
2. Decide the verdict, checking in this order:
   - merged, and at least one reviewer's latest review is "Approved": approved.
   - merged, without any approval: merged without approval.
   - closed without merging: closed.
   - open, and a reviewer's latest review is "Changes requested" and was made on the latest commit of the pull request: changes requested. List every change asked in those reviews and in the comments written after the latest commit: who asked, the file and line if any, and the text.
   - anything else (no reviews, only comments, "Changes requested" on an older commit, approved but not merged): pending. Say what is missing.
3. If the verdict is approved or merged without approval, move the task's Jira issue to done with jira_transitionJiraIssue, after finding the transition to done with the jira_* read tools. If the issue is already done, go on. If Jira does not let you, the verdict is pending: say what Jira answered.
4. Do not change anything else in GitHub or Jira: do not comment, approve or merge.
5. End your reply with this line and nothing after it:
Pull request review: <verdict>
Write one of approved, merged without approval, changes requested, closed or pending in place of <verdict>, without formatting.
