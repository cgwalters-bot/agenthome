---
name: commit-messages
description: How to write short commit messages and pull request descriptions (why, and only the essential what; implementation explanations go in docs and module docs), and how to fold fixes or review feedback into existing commits. Load before writing a commit message or pull request description, amending, or rebasing to address review.
---

# commit-messages

Rules for commit messages, layered on the `text-writing` skill; load it first for attribution, concision, avoiding duplication and the self-edit pass.

## Commit messages

Unless a project's contributing docs (look for CONTRIBUTING.md or an equivalent) say otherwise, use Linux kernel style: a subject such as `install: Explicitly label .ostree.cfs`, in the imperative mood ("Add", not "Adds"), under about 70 characters.

The body is primarily **why**, in a few sentences; the reader sees the what in the diff. Add only the essentials of what: the motivation, the problem, the one non-obvious consequence a reviewer needs ("Note the manifest becomes part of the GC root"). Most bodies are one to three short paragraphs; many are a single sentence. A "prep" commit can be just "Prep for handling X later." A trivial change can have no body at all.

How the code works does not go in the commit message. The message is read once, at review; the explanation is needed every time someone reads the code. Put the design, the data flow and the invariants in the project's docs or in module and item docs (`//!` and `///` in Rust), next to the code, and change those with the code. If the body starts walking through the implementation, move that text into docs and leave the message the reason.

Write like a developer talking to another, plainly, in the first person where it fits. These, from the operator's own history, are the register to aim for:

```
cli: Check for container before root

This has `bootc upgrade` inside a container image give a more useful
error message.
```

```
lib: Re-export containers_image_proxy in full

We currently expose a type from that, so we might as well
just re-export the whole thing.
```

```
prepareroot: Also accept composefs enabled=signed

This was an oversight, unfortunately having two different
programming languages here led to less code sharing.
```

Never paste the pull request description into a commit. A commit has no Executive summary or other headings, run or CI links, verification transcripts or review notes.

Avoid:
- restating the diff ("Changed function X to call Y instead of Z");
- `Changes:` or "What changed" sections, file-by-file lists, and bullet lists of implementation details; a short "While we're here:" list of unrelated small fixes is fine;
- test transcripts and command lists; one line on how it was verified, if anything;
- review bookkeeping ("Review: two passes, no blockers") in the commit; that belongs in the pull request;
- an overly formal or robotic tone.

Never add a `Signed-off-by` trailer, and never remove one a commit already has.

## Pull request descriptions

Pull request descriptions follow the `upstream-text` skill. The description may be longer than the commit, but the commit never grows to match it. A single-commit PR's description can repeat the commit body or say less; a series states the goal, not a summary of each commit. Where the task asks for verification, review or unfinished work, give each one line, not a transcript.

## Fixes and review feedback

Pushed history never contains `fixup!` or `squash!` commits, nor a standalone "Address review feedback" commit. Who wrote the commit being fixed decides how:

- **Your own commits:** squash the fix into the relevant commit (amend it, or `git commit --fixup=<sha>` then `git rebase --autosquash` locally before pushing). Reword the message if the change alters what it says.
- **The operator's commits:** squash into them the same way, keeping their author and existing trailers. Say in the PR reply or body which of their commits changed, so they can re-review the diff. If the run's environment doesn't name the operator's login, no commit counts as theirs.
- **Anyone else's commits:** never rewrite them (a conflict-only rebase is fine). Add a separate, normal commit with a real subject and the AI trailer.
