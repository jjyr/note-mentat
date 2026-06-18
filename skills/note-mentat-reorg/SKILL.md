---
name: note-mentat-reorg
description: Use when reorganizing Markdown source notes into agent-defined category folders from a Note Mentat plan. This is the opt-in path-changing mode for Obsidian or Markdown vault cleanup.
---

# Note Mentat Reorg

Reorganize source notes into category folders and delete merged source fragments after copying their content into collection pages. This mode changes file paths and links, so keep it opt-in.

## Git Gate

The vault must be inside a git work tree. Dirty Markdown files are the normal incremental input: `llm-plan` reads git status and sends git diff for modified notes. `reorg --apply` creates a git commit by default.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root and optional move root. Default move root is `.`, so category folders live directly under the vault root.
3. Generate a DeepSeek-backed plan:

```sh
python3 <skill>/scripts/organize_notes.py llm-plan <vault> --output .note-mentat/plan.json
```

4. If `llm-plan` reports no-op, report no reorg needed and stop.
5. Review `.note-mentat/plan.json` only when needed. It should include complete taxonomy, changed/deleted paths, DeepSeek summaries, assignments, and same-category `fragment_merge_actions`.
6. Apply:

```sh
python3 <skill>/scripts/organize_notes.py reorg <vault> --plan-file .note-mentat/plan.json --apply
```

7. Report moved files, deleted fragments, removed broken links, removed empty dirs, changed generated pages, and commit SHA.

## Reorg Semantics

The agent chooses abstract `category_id`. Python resolves destination as:

```text
<category.destination_dir>/<destination_name>
```

With `--move-root DIR`:

```text
DIR/<category.destination_dir>/<destination_name>
```

Python moves new or modified non-deleted files listed in the plan. For unchanged affected files, it moves only when `files[path].move` is true or `scope.full_rebuild` is true. It never moves generated `Indexes/`, `Collections/`, `.obsidian`, `.git`, `.trash`, `node_modules`, or `.note-mentat`.

For `fragment_merge_actions` with `delete_sources: true`, Python copies summary, keywords, source path, SHA, and original body into the collection page, then deletes source fragments. Sensitive fragments are not deleted.

After moving and deleting merged fragments, Python rewrites moved links, removes broken wiki/Markdown `.md` links while preserving visible text, removes empty directories except protected directories, and commits the result unless `--no-commit` is passed.

## References

Read only as needed:

- [references/vault-format.md](references/vault-format.md) for plan contract and generated page format.
- [references/script-usage.md](references/script-usage.md) for exact commands, validation, cleanup, and safety behavior.
