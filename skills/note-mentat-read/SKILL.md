---
name: note-mentat-read
description: Use when an agent needs to read and understand a Markdown note vault from existing Note Mentat Home, Indexes, Collections, and backlink structure. This is a read-only orientation skill for summarizing vault contents before edits.
---

# Note Mentat Read

Read and understand a note vault from its generated map. Read first; do not index or move files unless the user asks.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root. If unclear, use the current working directory.
3. Read the shared vault format reference at [../note-mentat-index/references/vault-format.md](../note-mentat-index/references/vault-format.md) before interpreting generated pages.
4. Read generated navigation first:
   - `Home.md`
   - `Indexes/*.md`
   - `Collections/*.md`
5. Use source notes only as needed to clarify specific topics, decisions, or gaps found through indexes.
6. Infer the vault's main language from generated pages and answer in that language unless the user asks otherwise.
7. Produce a compact vault orientation:
   - main topic areas
   - important source notes
   - short-fragment collections
   - likely stale or missing index areas
   - suggested next action, if any
8. If generated indexes are missing or stale, suggest `note-mentat-index`. Do not run it unless the user asks.

## Reading Pattern

Use fast file discovery first:

```sh
rg --files -g 'Home.md' -g 'Indexes/*.md' -g 'Collections/*.md' /path/to/vault
```

Then read only the relevant generated pages. Avoid loading the whole vault unless the task requires it.

## Output

Keep output actionable. For task planning, cite exact note paths. For high-level orientation, group by generated index topics.
