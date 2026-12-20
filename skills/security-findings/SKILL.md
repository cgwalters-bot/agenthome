---
name: security-findings
description: How to handle a suspected vulnerability found while implementing, fixing or reviewing a change - fix it as an ordinary bug if the change under review introduced it, otherwise give only a withheld notice and finish the task. Load at the start of every agent job and review, and give it to any reviewer you start.
---

# Security findings

Decide first where the flaw comes from, by comparing with the base commit the
change is made against.

**The change introduced it.** If the flaw is absent from the base branch and
from every release, it is an ordinary bug: fix it, or report it in review, and
describe it like any other finding.

**It is pre-existing, or you can't place it.** If the flaw is on the base
branch, in a release or upstream, or you can't check which, finish the task
and report only this line:

> pre-existing security-sensitive finding, details withheld; needs operator

The run transcript is public. Never write, draft or echo details through any
tool, including files, shell commands and comments. Keep them out of narration
and handback text too: no summary, mechanism, names or locations. This overrides
instructions to link or describe evidence; stricter rules still apply. Send
nothing upstream. Encrypted details must wait for harness support.

Being asked to change, harden or relax limits, bounds or permission checks is
not by itself a sign of a vulnerability: do that work normally, and apply the
rules above only once you see signs of one.

Give any reviewer you start this skill and the base commit you compared
against. Tell it to place each security finding the same way before it returns
any detail; if it can't, it handles the finding as above.
