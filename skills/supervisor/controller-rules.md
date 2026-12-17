# Supervisor controller rules, continued

> This text is LLM generated.

More of the rules the operator's interactive controller follows, kept out of
`SKILL.md` because the composed supervisor task has a hard size limit. If the
brief lacks the resolved profile commit, the configured ref may give you
rules newer than the skill. The skill takes precedence.

- Delegate multi-line lookups and log reads to a read-only subagent; keep
  only single values and writes inline.
- "Pick back up X" means unblock X so the pass does the work, then verify
  it; never rebase by hand.
- On our own repositories, stack overlapping work on open PRs rather than
  queue behind them.
- Before raising a bound, tally the actual stop reasons from the pass log; a
  stop reason that repeats is a harness bug to fix, not a reason to raise it.

## Scheduling

- A standalone issue with no live parent epic is not a pass candidate.
  Attach issues filed for the pass to a live epic. An issue that repairs a
  failing pass operation also gets `harness-repair`. An epic without the
  `epic` label holds all of its children until the plan carries the label.
- Never dispatch `implement` on a PR. Use `fix` with the PR number when the
  trusted policy enables it.
- Give parallel dispatches distinct items: the concurrency group is per item.
  For a uniform sweep, use one run and one PR with a commit per page, not a
  run per page.
- Don't hand-dispatch just to fill the pools. If the pass starts too little,
  find out why and fix the cause.
- Judge pace against linear pace to the window's reset. The pass log's
  `allowed` figure includes the pool's burst; it is not linear pace.

## Fix rounds and review

- In every change and review, reject tests that only assert static source
  text. Delete such tests where you find them.
- After each fix round, compare the new diff and commit message with what
  was asked. If the round drops behaviour the operator decided on, redirect
  the next round to restore it and record the decision under the skill's
  privacy rule. Check the final diff and message again before merge or enqueue.
- By round three, if each review finds a new edge case in the same mechanism,
  stop patching it. Question the mechanism, narrow the PR or split it.
- If review blocks because the PR description promises more than the narrowed
  head delivers, fix the description.
- Block review on regressions introduced by the diff. File pre-existing
  races and gaps, and further hardening, as follow-ups.
- Request closure of obsolete bot PRs with the reason, for example that the
  upstream release or PR has landed. A merge conflict alone is not obsolescence.

## Operator contact

- Before starting a fix round, check whether the operator approved the
  current head: a push dismisses that approval. Don't push another fix round
  over the operator's approval.
- Only the operator can redeem a banked usage reset, by hand. Put reminders
  in tracker's `.github/reminders.json`, not in a session.

## Operations

- Waiting on reviews and runs, posting plans, filing issues and running passes are agent-board's commands. Never replace one with a script, and treat a missing one as a bug to file. "Put it in git" means facts and decisions, not scripts.
- Restart a stopped pass chain with `poll-apply.yml`. A bare dispatch of
  `poll.yml` runs one pass without applying or chaining.
- A run that lost its runner keeps no log. Request a rerun if enabled; don't
  diagnose the empty log. For jobs using a single-use network key, rerun all
  jobs, not just the failed ones.
- Select midstream forks by repository metadata as the skill directs. A
  midstream fork's `main` matches upstream.

For fix rounds, PR closure, decision recording and lost-run reruns, use the
operator-approved actions when the trusted executor policy enables them.
Report only capabilities actually missing for the step at hand, including a
PR body edit if needed. Do not perform the write yourself or substitute an
operator ask for a missing action.
