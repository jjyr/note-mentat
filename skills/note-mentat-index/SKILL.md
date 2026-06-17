---
name: note-mentat-index
description: Use when creating or refreshing a Markdown note vault's generated Home page, category indexes, collections, and reciprocal backlinks without moving source notes. Best for Obsidian vault indexing and incremental index refreshes.
---

# Note Mentat Index

Refresh generated vault indexes without moving source notes. Python supplies signals; the agent owns language, taxonomy, file assignment, related notes, fragments, and merge decisions.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root. If unclear, use the current working directory.
3. If this appears to be the first run (`.note-mentat/state.json` missing and no source note has `note-mentat:related:start`), follow the first-run flow in [references/vault-format.md](references/vault-format.md): git-ignore `.note-mentat/` when applicable and recommend a commit or backup.
4. Run scan and write inventory:

```sh
python3 <skill>/scripts/organize_notes.py scan <vault> --output .note-mentat/inventory.json
```

5. If scan returns `requiresPlan: false`, report no changes and stop.
6. Read `.note-mentat/inventory.json`, changed/deleted source notes, and only relevant neighboring notes from `links`, `backlinks`, and `similarity_candidates`.
7. Decide language and labels. Priority: explicit user request, existing Home language, source filenames/folder names, then English. Put labels in the plan; do not pass language to Python.
8. Decide taxonomy. Keep existing taxonomy from `.note-mentat/state.json` unless scan signals or source reading justify rename, split, merge, or new category.
9. Write `.note-mentat/plan.json` following [references/vault-format.md](references/vault-format.md). Include complete taxonomy and only changed/affected file assignments.
10. Apply indexing:

```sh
python3 <skill>/scripts/organize_notes.py index <vault> --plan-file .note-mentat/plan.json --apply
```

11. Report summary counts and notable changed files.

## Agent Decisions

Use Python signals as recall, not authority:

- `tokens` and `keyword_candidates` reveal cheap lexical signals.
- `headings` and `first_line` reveal note intent.
- `links` and `backlinks` reveal graph context.
- `fragment_candidate` suggests short notes; agent decides final fragment membership.
- `similarity_candidates` suggests related notes; agent decides actual related paths.
- `sensitive` suggests link-only treatment.

Do not invent a plan when scan says no changes unless the user requested taxonomy review.

## References

Read only as needed:

- [references/vault-format.md](references/vault-format.md) for plan contract and generated page format.
- [references/script-usage.md](references/script-usage.md) for exact script options and validation behavior.
