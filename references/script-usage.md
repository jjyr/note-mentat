# Note Mentat Script Usage

Use this reference when you need exact command syntax, script options, config shape, cache behavior, or implementation details for the local `scripts/organize_notes.py` bundled with the installed skill.

## Commands

Index applies directly when the user invokes `note-mentat-index`. Use `--apply` for script-based execution.

```sh
python3 <installed skill>/scripts/organize_notes.py index /path/to/vault --language zh --apply
```

Optional preview, only when the user asks for it:

```sh
python3 <installed skill>/scripts/organize_notes.py index /path/to/vault --language zh
```

Index, then reorganize source notes:

Before applying, inspect the vault's git state. If it is a clean git repo, apply directly. If it is dirty or not under git, warn the user that file organization and links may change, recommend a backup or git commit, and wait for explicit confirmation. After confirmation, apply directly; do not run an extra dry-run unless the user asks for preview.

```sh
python3 <installed skill>/scripts/organize_notes.py reorg /path/to/vault --language zh --apply
```

For a dirty or non-git vault after explicit user confirmation:

```sh
python3 <installed skill>/scripts/organize_notes.py reorg /path/to/vault --language zh --apply --confirm-reorg-risk
```

Schedule mode does not schedule by itself. It prints instructions for the agent to use `note-mentat-schedule` to set up, inspect, stop, or cancel scheduled indexing with native Automations or another reliable scheduler when available.

```sh
python3 <installed skill>/scripts/organize_notes.py schedule /path/to/vault
```

## Options

- `--apply`: write changes. Without it, report planned changes only.
- `--config note-mentat.config.json`: use a custom theme config.
- `--language auto|en|zh`: choose output language. Agents should pass `zh` or `en` explicitly. Default `auto` is a fallback.
- `--max-chars N`: cap body text used for classification and token extraction. Default: `0`, meaning full note.
- `--no-cache`: ignore `.note-mentat/cache.json` and analyze all notes.
- `--move-root DIR`: optional destination wrapper for `reorg`. Default: `.`, meaning topic folders are created directly under the vault root.
- `--confirm-reorg-risk`: allow `reorg --apply` on a dirty or non-git vault. Use only after explicit user confirmation.

## Config Shape

```json
{
  "home": "Home.md",
  "themes": [
    {
      "id": "ideas",
      "title": "Ideas",
      "file": "Indexes/Ideas.md",
      "aggregate": "Collections/Idea Fragments.md",
      "description": "Raw concepts, brainstorms, and early designs.",
      "keywords": ["idea", "concept", "brainstorm"],
      "related": ["projects", "writing"]
    }
  ]
}
```

## First-Run Initialization

Before the first apply, check [vault-format.md](vault-format.md). If the vault has not been indexed before:

1. Ensure `.note-mentat/` is ignored by git when the vault is a git repo.
2. Recommend a git commit or backup before applying the first index pass.

## Index Internals

- Reads source Markdown except `.git`, `.obsidian`, `.trash`, `node_modules`, `Indexes`, `Collections`, and `.note-mentat`.
- Language should usually be selected by the agent and passed with `--language`. Selection priority: explicit user request, primary language of existing `Home.md`, primary language of source filenames and folder names, then English. Script `auto` uses the same fallback order.
- Strips generated blocks between `<!-- note-mentat:related:start -->` and `<!-- note-mentat:related:end -->` before analysis.
- Scores notes against configured themes. Path and title matches get high weight; keyword hits in body get lower weight.
- Uses full note text by default. `--max-chars` caps classification and token extraction for very large vaults.
- Picks highest-scoring theme as primary index. Near winners become related indexes.
- Marks fragments when a note has fewer than 5 non-empty lines or fewer than 300 characters.
- Builds similar-note links with lightweight token overlap. Path, filename, text, primary theme, and related themes become tokens. Top 3 similar notes become `Nearby notes`.
- Stores cache in `.note-mentat/cache.json`. Cache validity uses `mtime_ns`, file size, config hash, language, and `--max-chars`. Unchanged notes reuse cached classification, tokens, snippets, and related block.
- Writes generated files only when content differs from disk.
- Sensitive notes are linked only; snippets are not copied into collection pages.

## Reorg Rules

If the vault is a clean git repo, apply directly. If the vault is dirty or not under git, warn the user to commit or back up and require explicit confirmation before applying. Use preview only when the user asks for it.

`reorg` first computes the same classification, then maps each source note to:

```text
<Theme Title>/<safe filename>.md
```

If `--move-root DIR` is set, the destination becomes `<move-root>/<Theme Title>/<safe filename>.md`.

It rewrites exact path-style wiki links and Markdown `.md` links from old paths to new paths, regenerates `## Related`, writes the destination file, then removes the old source file after the new file is written. Preview mode reports `movedFiles` without writing.

## Validation

After applying changes:

```sh
git diff --check
rg -n "note-mentat:related:start" -g '*.md' /path/to/vault
```

For generated-link validation, run the script again without `--apply`; it prints counts and generated-link errors.
