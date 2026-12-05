---
name: text-writing
description: Shared rules for all generated text for people (commit messages, pull request descriptions, issues, comments, reviews) - attribution, concision, avoiding duplication and a self-edit pass. Load before writing any of them; medium-specific skills such as commit-messages and upstream-text build on this one.
---

# text-writing

Shared rules for generated text, whatever the medium. The medium-specific skills (`commit-messages`, `upstream-text`) layer on top of this; load them too when they apply, and where they set a structure or length, theirs wins.

## Attribution

Generated text carries the line `Generated-by: https://github.com/cgwalters/#llms`; for a commit it is a trailer, for a pull request, review or comment the last line. Leave it out of a commit when the run's instructions say the harness adds its own attribution trailer, so a commit never carries two. Never name a model, provider or tool. A deployment that sets its own attribution URL or trailer is authoritative for every medium, and a project's own guidelines win over both.

## Avoid text dumps

Most text should be one or two paragraphs that say what the reader needs. Details sometimes matter: link to their sources (repositories, commits, issues, run logs, documents) instead of copying them in. Where the medium renders it and its own skill allows it, put unavoidable long detail in a collapsed `<details>` section; a commit message has no such section, so leave that detail out.

## Avoid duplicating content

If existing text already carries something (the issue description, a previous comment, the commit message a pull request contains, the message you are amending), don't repeat it; link or refer to it.

## Self-edit before sending

After drafting, reread each sentence and rewrite it the way a colleague would say it out loud: plain verbs, concrete subjects, normal word order, even if it gets a few words longer. Rewrite any sentence that:

- negates through a determiner or quantifier ("starts no workflow", "has no effect on any") instead of a plain verb ("won't start", "doesn't affect");
- makes an abstraction or nominalization the subject or object where a person, tool or concrete thing could be;
- opens with a label and colon ("On dropping X:", "Net:", "Bottom line:") instead of a sentence;
- needs rereading to parse: stacked clauses, word order reversed to save a word, or a pronoun with an unclear referent.

For example:

- "On dropping bootc-bot: the release workflows would then run on GITHUB_TOKEN, and GitHub starts no workflow for events that token causes." → "If we drop bootc-bot, the release workflows run on GITHUB_TOKEN, and GitHub won't start a workflow triggered by the default GitHub Actions bot."
- "Net: no change to any caller is required." → "Callers don't need to change anything."
- "Deletion of the branch was performed by the bot." → "The bot deleted the branch."
