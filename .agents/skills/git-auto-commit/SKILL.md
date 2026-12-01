---
name: git-auto-commit
description: Automatically commits and pushes only the files changed by each completed task. Use after project-workflow Phase 4 verification, or whenever the user asks to save finished work to git.
---

# Git Auto-Commit

Run this workflow at the end of every task where files were changed, right after `project-workflow` Phase 4 verification passes. No extra permission is needed for this step.

## Preconditions (if any fail, make no commit)

- The task was explicitly approved and Phase 4 verification passed.
- No merge / rebase / cherry-pick is in progress (`.git/MERGE_HEAD`, `.git/rebase-merge`, `.git/rebase-apply` absent).
- HEAD is on a normal branch, not detached.
- At least one task-related file actually changed.

## Rules

1. **Scope only task files.** Stage explicit paths changed by this task. Never run `git add -A`, `git add .`, or `git commit -a`.
2. **Never commit:** `.env*`, keys/tokens, logs, build output, or unrelated user changes. Leave unrelated modified files untouched and mention them in the report.
3. **One commit per completed task.** Do not bundle unrelated files into one commit.
4. **Message format:** Conventional Commits - `type(scope): short summary`
   - types: `feat`, `fix`, `docs`, `refactor`, `chore`, `test`, `perf`, `build`, `ci`
   - example: `feat(skill): add git auto-commit workflow`
   - Add a short body only when the "why" is not obvious from the subject.
5. **Commit, then push** to the current branch: `git push origin <branch>`.
6. **Never force push**, never rebase, never amend already-pushed commits.
7. On push failure (auth, network, remote diverged): keep the local commit, do not retry destructive operations, and report the exact error plus what the user must do.
8. If a precondition fails, make no commit and state the reason in one line.

## Steps

1. Check state: `git status --short` and `git branch --show-current`.
2. Stage task files explicitly: `git add -- <path1> <path2> ...`
3. Confirm scope: `git diff --cached --stat` must show only intended files.
4. Commit: `git commit -m "<type>(<scope>): <summary>"`
5. Push: `git push origin <branch>`
6. Report: commit hash + subject, pushed branch, and files intentionally left uncommitted.

## Report format

```text
Committed abc1234 feat(skill): add git auto-commit workflow
Pushed: master -> origin/master
Left untouched: README.md, docs/MCP_SETUP.md
```
