---
name: note-mentat-move
description: Use when moving Markdown source notes into theme folders after refreshing generated indexes. This is the opt-in moving mode for Obsidian or Markdown vault cleanup.
---

# Note Mentat Move

Index the vault, then move source notes into topic folders. This mode changes file paths, so keep it opt-in.

## Confirmation Gate

Before running any apply command that moves files, warn the user that this can update the vault's file organization and many links. Ask them to confirm one of these is true:

- They have a current backup.
- The vault is under git and they have committed or otherwise saved the current state.
- They explicitly accept running without a backup.

Do not run `move --apply` until the user confirms. A dry-run is allowed before confirmation because it does not write files.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root and the desired move root. Default: `Organized Notes/`.
3. Dry-run first unless the user explicitly requested immediate apply.
4. Before apply, show the confirmation warning and verify backup/git commit/explicit acceptance.
5. Follow the generated layout and related-block rules in the shared vault format reference at [../note-mentat-index/references/vault-format.md](../note-mentat-index/references/vault-format.md).
6. Refresh the generated index structure first:
   - `Home.md`
   - `Indexes/*.md`
   - `Collections/*.md`
   - replaceable `## Related` blocks
7. Move each source note to `<move-root>/<Theme Title>/<safe filename>.md`.
8. Rewrite exact path-style wiki links and Markdown `.md` links from old paths to new paths.
9. Do not move generated `Indexes/`, `Collections/`, `.obsidian`, `.git`, `.trash`, `node_modules`, or `.note-mentat`.
10. Validate generated links and report moved files.

## Script

Use the bundled Python script when deterministic moving is enough. For exact commands, options, config shape, cache behavior, index internals, move rules, generated vault format, and validation commands, read:

- [../note-mentat-index/references/script-usage.md](../note-mentat-index/references/script-usage.md)
- [../note-mentat-index/references/vault-format.md](../note-mentat-index/references/vault-format.md)

## Safety

Prefer a dry-run summary before applying. If the vault is under git, ask the user to commit before apply, then inspect the diff after moving. Do not schedule this mode unless the user explicitly asks.
