---
name: note-mentat-index
description: Use when creating or refreshing a Markdown note vault's generated Home page, topic indexes, short-note collections, and reciprocal backlinks without moving source notes. Best for Obsidian vault indexing and incremental index refreshes.
---

# Note Mentat Index

Create or refresh generated vault indexes without moving original notes. Prefer Obsidian-style wiki links because they create backlinks automatically.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root. If unclear, use the current working directory.
3. Run a dry-run first for large or unfamiliar vaults.
4. Detect the vault's main language and generate `Home.md`, index pages, collection pages, and related blocks in that language. Override only when the user asks.
5. Update only generated artifacts that changed:
   - `Home.md`
   - `Indexes/*.md`
   - `Collections/*.md`
   - replaceable `## Related` blocks in source notes
6. Do not delete, move, or rename original notes.
7. For sensitive notes, link only. Do not copy snippets into collection pages.
8. Validate generated links and report summary counts.

## Script

Use the bundled Python script when deterministic maintenance is enough. For exact commands, options, config shape, cache behavior, index internals, and validation commands, read [references/script-usage.md](references/script-usage.md).

## Index Behavior

The index pass analyzes source notes, detects main language, classifies each note into themes, aggregates short fragments, writes generated pages only when content changes, and reuses `.note-mentat/cache.json` for unchanged notes.

If automatic classification is weak, inspect generated indexes and patch the theme config or script rules. Keep original note bodies intact.
