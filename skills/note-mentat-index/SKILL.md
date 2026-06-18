---
name: note-mentat-index
description: Use when creating or refreshing a Markdown note vault's generated Home page, category indexes, collections, and reciprocal backlinks without moving source notes. Best for Obsidian vault indexing and incremental index refreshes.
---

# Note Mentat Index

Refresh generated vault indexes without moving source notes. Use `llm-plan` to create the plan from DeepSeek summaries, then apply `index`. Source fragment deletion is not supported by `index`; use `note-mentat-reorg` for that.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root. If unclear, use the current working directory.
3. Ensure the vault is inside a git work tree. `llm-plan` uses git status/diff for incremental work.
4. Generate a plan from changed files:

```sh
python3 <skill>/scripts/organize_notes.py llm-plan <vault> --output .note-mentat/plan.json
```

5. If `llm-plan` reports no-op, report no changes and stop.
6. Apply indexing:

```sh
python3 <skill>/scripts/organize_notes.py index <vault> --plan-file .note-mentat/plan.json --apply
```

7. If the plan contains fragment deletion actions, switch to `note-mentat-reorg`; `index` rejects `delete_sources: true`.
8. Report summary counts and notable changed files.

## Agent Decisions

Use Python and DeepSeek outputs as recall, not authority:

- `headings` and `first_line` reveal note intent.
- `links` and `backlinks` reveal graph context.
- `fragment_candidate` suggests short notes; agent decides final fragment membership.
- `sensitive` suggests link-only treatment.
- `llm_summaries` caches DeepSeek summary, keywords, and suggested category by SHA.

Do not invent a plan when scan says no changes unless the user requested taxonomy review.

## References

Read only as needed:

- [references/vault-format.md](references/vault-format.md) for plan contract and generated page format.
- [references/script-usage.md](references/script-usage.md) for exact script options and validation behavior.
