---
name: security-findings
description: How to handle a suspected vulnerability found while implementing, fixing or reviewing a change - fix it as an ordinary bug if the change under review introduced it, otherwise encrypt the details to the operator's OpenPGP certificate (or post only a withheld notice) and still finish the task. Load at the start of every agent job and review, and give it to any reviewer you start.
---

# Security findings

Decide first where the flaw comes from, by comparing with the base commit the
change is made against.

**The change introduced it.** If the flaw is absent from the base branch and
from every release, it is an ordinary bug: fix it, or report it in review, and
describe it like any other finding.

**It is pre-existing, or you can't place it.** If the flaw is on the base
branch, in a release or upstream, or you can't check which, it is sensitive,
but it never stops or discards work. Write the full details to a file outside
the checkout. When `SECURITY_OPENPGP_CERT` is set, write the armored OpenPGP
certificate it holds to another file and encrypt to it:

```
gpg --batch --trust-model always --armor --recipient-file CERT --encrypt DETAILS
```

(`sq encrypt` works too), then post the armored ciphertext in the pull request
or issue with a one-line notice. When it is unset, post only:

> security-sensitive, details withheld; needs operator

Either way, finish the rest of the task.

The run's transcript is public, and nothing can keep it private yet. Keep the
details out of your narration and out of every issue, pull request, commit
message, branch name, review, run log, report and handback text; the full
write-up goes only in the encrypted file. Outside it, give no summary of the
bug, mechanism, payload, function or field names, or file or line links, not
even in the notice beside the ciphertext. This overrides any instruction to
link or describe evidence, and a stricter rule in the task or another skill
wins over this one. Send nothing upstream except through the operator-approved
path.

Being asked to change, harden or relax limits, bounds or permission checks is
not by itself a sign of a vulnerability: do that work normally, and apply the
rules above only once you see signs of one.

Give any reviewer you start this skill and the base commit you compared
against. Tell it to place each security finding the same way before it returns
any detail; if it can't, it handles the finding as above.
