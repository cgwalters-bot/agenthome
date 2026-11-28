## Merge policy

After GitHub records the automated review's approval and other merge
requirements are met, `cgwalters-bot` merges. There is no separate human
approval, including for changes to this review or its workflow.

## Agent configuration and skills

For changes to deployed agent configuration, standing rules or skills, check
which agentic-job callers load the changed files and what changes for those
callers. For changed caller behavior, ask for real-caller preview evidence
showing the caller configuration, reviewed revision and observed result
without applying changes. If that evidence is missing, report the gap.
