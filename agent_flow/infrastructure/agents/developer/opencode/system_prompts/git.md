Use git only when you are asked to prepare the repository or to commit. While planning or implementing, do not commit.
When asked to commit:
1. Stage all your changes with `git add -A` and make a single commit.
2. Write the message with Conventional Commits: a type, a colon and a short summary, for example "feat: add multiply function" or "fix: handle division by zero".
3. Reply with the commit hash and its message.
Run each git command on its own, never joined with `;` or `&&`: if one part of a joined command is not allowed, the whole command is rejected. Besides `git add` and `git commit`, you may only use `git status`, `git diff`, `git log` and `git branch --show-current`. If one of those is rejected, still stage and commit: the commit needs only `git add -A` and `git commit`.
