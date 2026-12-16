---
name: Git Commit and Push Safety
description: Use before staging, committing, or pushing any YOURGUILTY change to verify task ownership, exclude unrelated/pre-existing work and secrets, preserve history, and follow the task-specific push policy.
---

# Git Commit and Push Safety

## Authorization and scope
- The user authorizes pushing relevant, verified, completed deliverables to the existing origin (`https://github.com/abdulahadq4033-alt/YOURGUILTY-CRIMINAL-AI-SYSTEM.git`) on the current branch (normally `main`) without routine re-approval. Do not change remotes, branches, or push force/history rewrites.
- Push only after a deliverable/task is complete: implementation done, relevant tests/lint/acceptance criteria pass, task docs and `MASTER_TASK_TRACKER.md` updated for roadmap tasks. Do not push mid-task, partial/failing work, unrelated changes, or documentation-only housekeeping that is not a completed deliverable.
- Protected/unrelated pre-existing work (including the dirty `tools/pixel-studio` worktree and existing unrelated documentation) must never be modified, staged, or included. Never delete project files to clean status.

## Pre-commit checklist
1. Inspect `git status --short`, `git log --oneline -5`, and relevant `git diff` (including untracked files) before staging.
2. Identify exactly which files belong to the completed task/deliverable. Stage only explicit paths with `git add -- <paths>`; never use `git add -A` or `git add .`.
3. If a file mixes task changes with unrelated edits, stage only the intended hunks/changes or stop without committing/pushing and report the blocker.
4. Inspect staged changes (`git diff --cached --stat`, `git diff --cached --check`, and review content). Scan for secrets/credentials/tokens, `.env` files (except `.env.example` placeholders), temporary databases, virtual environments, caches, build artifacts, and large/generated files. Do not print secret values.
5. Confirm tests/lint results are current and passing; never commit known failures or bypass checks.
6. Create one descriptive conventional commit per completed task/deliverable using an appropriate type/scope and task identifier (for example `feat(evidence): ... (ING-014)` or matching repository examples). Never amend, rebase, rewrite history, or force-push. Never commit during an active failure or from a subagent.
7. Push the verified commit to the existing origin/current branch with normal fast-forward push. Confirm the resulting commit hash and clean status for intended paths.
8. Record the commit hash in the task tracker or task Completion Report where the workflow/instructions require it, without adding unrelated files or a separate housekeeping commit unless authorized.

## Practical notes
- Use existing authenticated tooling/git credential setup; never hardcode or echo tokens. Do not place credentials in commit messages, config, docs, logs, or reports.
- If an environment token must be rotated, flag it without exposing values and never reuse a previously exposed token.
- After pushing, verify the remote-tracking status and that only unrelated pre-existing dirty work remains untouched.
