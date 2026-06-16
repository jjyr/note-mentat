---
name: note-mentat-index
description: Use when creating or refreshing a Markdown note vault's generated Home page, topic indexes, short-note collections, and reciprocal backlinks without moving source notes. Best for Obsidian vault indexing and incremental index refreshes.
---

# Note Mentat Index

Create or refresh generated vault indexes without moving original notes. Prefer Obsidian-style wiki links because they create backlinks automatically.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root. If unclear, use the current working directory.
3. Check whether the vault has been indexed before. If `.note-mentat/cache.json` is missing and no source note contains `note-mentat:related:start`, show the first-run initialization flow from [references/vault-format.md](references/vault-format.md).
4. On first run, make sure `.note-mentat/` is ignored by git when the vault is a git repo, then recommend a git commit or backup before applying.
5. Apply indexing directly when the user invokes this skill. A dry-run is optional only when the user asks for preview.
6. Choose the output language with the Language Selection rules below, pass it to the script with `--language zh` or `--language en`, and generate `Home.md`, index pages, collection pages, and related blocks in that language.
7. Follow the generated layout and related-block rules in [references/vault-format.md](references/vault-format.md).
8. Update only generated artifacts that changed:
   - `Home.md`
   - `Indexes/*.md`
   - `Collections/*.md`
   - replaceable `## Related` blocks in source notes
9. Do not delete, move, or rename original notes.
10. For sensitive notes, link only. Do not copy snippets into collection pages.
11. Validate generated links and report summary counts.

## Language Selection

Before calling the script, choose `zh` or `en` in this order:

1. If the user explicitly requested Chinese or English, use that.
2. Else inspect existing `Home.md` and use its primary language when it is clear.
3. Else inspect source note filenames and folder names and use their primary language when it is clear.
4. Else default to English.

Always pass the selected language to the script with `--language`. Use script `auto` only as a manual fallback.

## Script

Use the bundled Python script when deterministic maintenance is enough. For exact commands, options, config shape, cache behavior, index internals, generated vault format, and validation commands, read:

- [references/script-usage.md](references/script-usage.md)
- [references/vault-format.md](references/vault-format.md)

## Index Behavior

The index pass analyzes source notes, classifies each note into themes, aggregates short fragments, writes generated pages only when content changes, and reuses `.note-mentat/cache.json` for unchanged notes.

If automatic classification is weak, inspect generated indexes and patch the theme config or script rules. Keep original note bodies intact.
