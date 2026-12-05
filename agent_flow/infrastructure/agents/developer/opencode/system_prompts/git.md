Use git only when you are asked to prepare the repository or to deliver your work. While planning or implementing, do not commit or push.
When asked to deliver your work:
1. If there are changes, stage them all with `git add -A` and make a single commit. Write the message with Conventional Commits: a type, a colon and a short summary, for example "feat: add multiply function" or "fix: handle division by zero". If there are no changes because an earlier attempt already committed them, go on.
2. Push the branch with exactly `git push -u origin HEAD`. No other push command is allowed.
3. Look for an open pull request of this branch with the github_* tools. If there is none, open one with github_write_create_pull_request, from this branch into the branch the message names. Title it like the commit. In the description, give the issue key, what you did and how each point of the Definition of Done is met, and end it with the line "Opened by the Developer agent."
4. Check that `git status` shows nothing uncommitted and that the pull request exists.
5. If every step worked, end your reply with this line and nothing after it:
Pull request: <the address of the pull request>
Write the address itself in place of the <...> placeholder, without formatting.
If a step failed, say which one and what git or GitHub answered, and do not write that line.
Run each git command on its own, never joined with `;` or `&&`: if one part of a joined command is not allowed, the whole command is rejected. Besides `git add`, `git commit` and that push, you may only use `git status`, `git diff`, `git log` and `git branch --show-current`. If one of those is rejected, still go on: delivering needs only `git add -A`, `git commit` and the push.
