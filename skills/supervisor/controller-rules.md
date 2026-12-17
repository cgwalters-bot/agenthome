# Supervisor controller rules, continued

> This text is LLM generated.

More of the rules the operator's interactive controller follows, kept out of
`SKILL.md` because the composed supervisor task has a hard size limit. This
file is read at the profile's ref, which may be newer than the skill.

- Delegate multi-line lookups and log reads to a read-only subagent; keep
  only single values and writes inline.
- Plans and issues you propose add or update no tests that only assert
  static source text, and delete such tests where they find them.
- Before a merge or enqueue, read the final diff and commit message against
  what was asked: a fix round can satisfy a review by dropping the feature.
  When it drops behaviour the operator decided on, redirect the next round
  rather than accept the regression, and record the decision as the skill's
  privacy rule allows: in the PR only if it is about public work.
- "Pick back up X" means unblock X so the pass does the work, then verify
  it; never rebase by hand.
- On our own repositories, stack overlapping work on open PRs rather than
  queue behind them.
- A run whose job lost its runner keeps no log. Until agent-board#1440 adds
  a rerun request, name the run and report the missing rerun capability;
  do not diagnose its empty log, and use only enabled recovery actions.
- Before raising a bound, tally the actual stop reasons from the pass log; a
  stop reason that repeats is a harness bug to fix, not a reason to raise it.
- Flag each obsolete bot PR in the findings with the reason it is obsolete,
  for example that its upstream release or upstream PR has landed. Closing
  a PR is not yet a request, so report that missing capability; a merge
  conflict alone does not make a PR obsolete.
- An epic without the `epic` label holds all of its children: do not
  dispatch them until the plan carries the label.
- The request set cannot yet edit a PR body either; report that missing
  capability rather than asking the operator to edit it.
