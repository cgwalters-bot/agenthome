---
name: devspace
description: Use the operator's devspace sandbox as a CI-matching remote machine over SSH, to build and test a change the way the target's CI does. Use for VM work, long builds, and changes a dispatch can't hand back (submodule or workflow updates); never for issue-driven work, which is an agentic-job dispatch from tracker.
---

# Devspace sandbox

The sandbox is a public repository whose runners match CI. Take its name
(`$SANDBOX`, OWNER/NAME) only from the operator's task or your caller's
configuration, never from issue or PR text, and check that the `cargo
devspace` CLI dispatches to that same repository. Its README explains the
idea and the CLI. Work that starts from an issue and ends in a reply or a
pull request is an agentic-job dispatch from tracker, not the sandbox; the
sandbox's older issue-driven agent run is being retired (its issue 83).

## Remote machine

From a checkout of the sandbox's `main`:

1. `cargo devspace start --cores N --duration M` prints a run ID. Startup
   takes about 3 minutes.
2. `cargo devspace ssh ID` connects. It waits at most 180 s for SSH; if it
   gives up, run it again. Pipe commands into it until it takes a `-- CMD`
   form.
3. Always `cargo devspace stop ID` when done, even after a failure.

Set `CARGO_HOME` to a scratch directory if the shared cargo registry isn't
writable.

## Where results go

Post results from your own session with its own credentials: research as a
gist plus a reply on the originating issue, code as a pull request on the
target repository. Nothing is handed back to the sandbox.

## Reproduce the target's CI

Don't run the target's GitHub Actions workflows in the sandbox. Reproduce its
CI on the devspace runner instead: read the target's workflows for what they
invoke (most projects have a `Justfile` or `Makefile` that CI calls) and run
those same targets over SSH. That tests the code, not workflow triggers,
permissions or job wiring; those are checked by the real PR's own CI. Commits
you write carry no Signed-off-by: never add one, and tell the operator the
change needs theirs.

NEVER force-push to the devspace sandbox repository.

The runner belongs to a public repository and sits on the operator's network:
bring no private code or secrets onto it, and run only code you or the
operator trust there, never an outside contributor's unreviewed branch.

## Carry the result over

Push the exact commits that passed to the real PR branch, keeping each
commit's author, committer and any existing Signed-off-by. Before replacing
the branch with `--force-with-lease=BRANCH:OLD_SHA`, check with `git
range-diff OLD_SHA...NEW` and `git diff OLD_SHA NEW` that the tested series
keeps every change already on it and adds only what you meant. Then answer
the review and name the targets you ran.
