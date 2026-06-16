---
name: note-mentat-reorg
description: Use when reorganizing Markdown source notes into theme folders after refreshing generated indexes. This is the opt-in reorganization mode for Obsidian or Markdown vault cleanup.
---

# Note Mentat Reorg

Index the vault, then reorganize source notes into topic folders. This mode changes file paths, so keep it opt-in.

## Confirmation Gate

Before running any apply command that moves files, inspect the vault's git state.

- If the vault is a git repo and `git status --short` is clean, apply directly.
- If the vault is not a git repo, or git has uncommitted changes, warn the user that reorg can update file organization and many links. Recommend a backup or git commit. Ask for explicit confirmation before applying.

For script execution, clean git vaults use `reorg --apply`. Dirty or non-git vaults use `reorg --apply --confirm-reorg-risk` only after user confirmation. Do not insert an extra dry-run step unless the user explicitly asks for preview.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root and the desired reorg root. Default: `Organized Notes/`.
3. Check whether the vault is a clean git repo with `git -C <vault-root> status --short`.
4. If clean, run apply directly. If dirty or non-git, warn the user to commit or back up, then apply with `--confirm-reorg-risk` only after explicit confirmation.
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

Use the bundled Python script when deterministic reorganization is enough. For exact commands, options, config shape, cache behavior, index internals, reorg rules, generated vault format, and validation commands, read:

- [../note-mentat-index/references/script-usage.md](../note-mentat-index/references/script-usage.md)
- [../note-mentat-index/references/vault-format.md](../note-mentat-index/references/vault-format.md)

## Safety

Clean git repo means reorg may run immediately. Dirty or non-git vault means warn, recommend backup or commit, then wait for user confirmation. Inspect the diff after moving. Do not schedule this mode unless the user explicitly asks.
