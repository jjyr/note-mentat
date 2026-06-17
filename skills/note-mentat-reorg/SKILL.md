---
name: note-mentat-reorg
description: Use when reorganizing Markdown source notes into agent-defined category folders from a Note Mentat plan. This is the opt-in path-changing mode for Obsidian or Markdown vault cleanup.
---

# Note Mentat Reorg

Reorganize source notes into category folders. This mode changes file paths and links, so keep it opt-in.

## Confirmation Gate

Before any `reorg --apply` that moves files:

- Clean git repo: apply directly.
- Dirty git repo or non-git vault: warn that file organization and links may change, recommend backup or git commit, and wait for explicit user confirmation.

After confirmation, run apply directly with `--confirm-reorg-risk`. Do not insert an extra dry-run unless the user asks for preview.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root and optional move root. Default move root is `.`, so category folders live directly under the vault root.
3. Run scan:

```sh
python3 <skill>/scripts/organize_notes.py scan <vault> --output .note-mentat/inventory.json
```

4. If there are no changed files, no deleted files, and no taxonomy change is needed, report no reorg needed and stop.
5. Read `.note-mentat/inventory.json`, changed/deleted source notes, and relevant neighboring notes.
6. Decide language, labels, taxonomy, category assignments, related notes, fragment membership, and merge actions. Python does not classify.
7. Write `.note-mentat/plan.json` following [references/vault-format.md](references/vault-format.md). Include:
   - complete taxonomy.
   - `scope.changed_paths` exactly from scan.
   - `scope.deleted_paths` exactly from scan.
   - `scope.affected_paths` for unchanged notes that must be touched.
   - `files` only for changed/affected notes that need assignment or movement.
   - `move: true` only when an unchanged affected file should move; leave it false or omit it when the file only needs related-link updates.
8. Check git state. If clean, apply:

```sh
python3 <skill>/scripts/organize_notes.py reorg <vault> --plan-file .note-mentat/plan.json --apply
```

9. If dirty/non-git and user confirmed risk, apply:

```sh
python3 <skill>/scripts/organize_notes.py reorg <vault> --plan-file .note-mentat/plan.json --apply --confirm-reorg-risk
```

10. Report moved files, removed broken links, removed empty dirs, and changed generated pages.

## Reorg Semantics

The agent chooses abstract `category_id`. Python resolves destination as:

```text
<category.destination_dir>/<destination_name>
```

With `--move-root DIR`:

```text
DIR/<category.destination_dir>/<destination_name>
```

Python moves new or modified files listed in the plan. For unchanged affected files, it moves only when `files[path].move` is true or `scope.full_rebuild` is true. It never moves generated `Indexes/`, `Collections/`, `.obsidian`, `.git`, `.trash`, `node_modules`, or `.note-mentat`.

After moving, Python rewrites moved links, removes broken wiki/Markdown `.md` links while preserving visible text, and removes empty directories except protected directories.

## References

Read only as needed:

- [references/vault-format.md](references/vault-format.md) for plan contract and generated page format.
- [references/script-usage.md](references/script-usage.md) for exact commands, validation, cleanup, and safety behavior.
