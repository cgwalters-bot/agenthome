---
name: issue-dispatch
description: Turn a change the operator suggests in conversation ("what if we…", "let's add…", "X should…") into a tracking issue on the owning repository and dispatch it as an agent job instead of doing the work yourself. Load when the operator suggests a change to a repository rather than asking you to make it, or names this skill; not for questions, work they want done in this session, or a fix round on an open pull request.
---

# Dispatch a suggested change as an issue

The suggestion is not a task for you; it is work to dispatch as a job. Don't
make the change. At most do a few quick reads to find the owning repository and
any issue that already covers it; the job does the research.

## File one tracking issue

File it on the repository that owns the code, not on a central tracker. For
upstream code, use our admitted fork or its authorized tracker; if there is
neither, file nothing and tell the operator so. Quote
the operator's words, say what is wrong today, and add a short checklist only if
several repositories or steps are involved. Extend an issue that already covers
the change instead of filing another. Link any epic. Follow the `text-writing`
and `upstream-text` skills for the text.

Keep it public-safe: nothing private or security-sensitive in a public issue,
and nothing sent upstream.

## Dispatch it

Dispatch only if the issue is on the admitted work repository. For upstream
code that means our admitted fork, never upstream. If the issue is tracked
elsewhere, leave it undispatched: `--brief` targets the issue's own repository.

Write a brief saying what to deliver, what not to do and how to check it. Use
`agent-board dispatch ISSUE --kind implement --pool POOL --brief FILE` so
dispatch posts and sends the brief you previewed, not a plan it picks from the
issue. Pass `--caller`, `--workflow`, `--operator`, `--planner` and the pool from
trusted caller settings. For both `--dry-run` and `--apply`, pass `--config FILE`
with the local path to [`.github/pass.json`](https://github.com/cgwalters-forge/tracker/blob/main/.github/pass.json)
from a trusted checkout of `cgwalters-forge/tracker`'s `main`.
Use a build with [pass admission for brief dispatch](https://github.com/cgwalters-forge/agent-board/pull/1496).

Check that the dry run previews the intended request, then apply with the same
brief and settings. A start needs write access as the configured operator or
planner and permission to dispatch the workflow; preview alone doesn't prove
either. Dispatch refuses when the board is at its WIP limit, the pool is held,
it would replace a queued run, or work is already under way. If dispatch
refuses or the required tool, config or permissions are missing, report it and
wait. Never work around the refusal or seek another credential.

## Report and carry on

Tell the operator in a few sentences what you filed, with the issue and run
links, then resume what you were doing. Don't wait for the run.
