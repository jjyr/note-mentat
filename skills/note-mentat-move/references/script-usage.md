# Note Mentat Script Usage

Use this reference when you need exact command syntax, script options, config shape, cache behavior, or implementation details for `scripts/organize_notes.py`.

## Commands

Dry-run first when the vault is large or unfamiliar. Omit `--apply` for dry-run.

```sh
python3 <installed note-mentat-move skill>/scripts/organize_notes.py index /path/to/vault
```

Apply an index refresh:

```sh
python3 <installed note-mentat-move skill>/scripts/organize_notes.py index /path/to/vault --apply
```

Index, then move source notes:

Before adding `--apply`, warn the user that file organization and links may change. Confirm that they have a backup, a git commit, or explicit acceptance to run without either.

```sh
python3 <installed note-mentat-move skill>/scripts/organize_notes.py move /path/to/vault --move-root "Organized Notes" --apply
```

Schedule mode does not schedule by itself. It prints instructions for the agent to use `note-mentat-schedule` to set up, inspect, stop, or cancel scheduled indexing with native Automations or another reliable scheduler when available.

```sh
python3 <installed note-mentat-move skill>/scripts/organize_notes.py schedule /path/to/vault
```

## Options

- `--apply`: write changes. Without it, report planned changes only.
- `--config note-mentat.config.json`: use a custom theme config.
- `--language auto|en|zh`: choose output language. Default: `auto`.
- `--max-chars N`: cap body text used for classification and token extraction. Default: `0`, meaning full note.
- `--no-cache`: ignore `.note-mentat/cache.json` and analyze all notes.
- `--move-root DIR`: destination root for `move`. Default: `Organized Notes`.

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

## Index Internals

- Reads source Markdown except `.git`, `.obsidian`, `.trash`, `node_modules`, `Indexes`, `Collections`, and `.note-mentat`.
- Detects main language by comparing CJK characters against Latin letters across the vault. Chinese-heavy vaults use Chinese defaults; otherwise English defaults are used.
- Strips generated blocks between `<!-- note-mentat:related:start -->` and `<!-- note-mentat:related:end -->` before analysis.
- Scores notes against configured themes. Path and title matches get high weight; keyword hits in body get lower weight.
- Uses full note text by default. `--max-chars` caps classification and token extraction for very large vaults.
- Picks highest-scoring theme as primary index. Near winners become related indexes.
- Marks fragments when a note has fewer than 5 non-empty lines or fewer than 300 characters.
- Builds similar-note links with lightweight token overlap. Path, filename, text, primary theme, and related themes become tokens. Top 3 similar notes become `Nearby notes`.
- Stores cache in `.note-mentat/cache.json`. Cache validity uses `mtime_ns`, file size, config hash, language, and `--max-chars`. Unchanged notes reuse cached classification, tokens, snippets, and related block.
- Writes generated files only when content differs from disk.
- Sensitive notes are linked only; snippets are not copied into collection pages.

## Move Rules

Do not apply this command until the user confirms backup/git commit/explicit acceptance. Dry-run is safe because it only reports planned moves.

`move` first computes the same classification, then maps each source note to:

```text
<move-root>/<Theme Title>/<safe filename>.md
```

It rewrites exact path-style wiki links and Markdown `.md` links from old paths to new paths, regenerates `## Related`, writes the destination file, then removes the old source file after the new file is written. Dry-run reports `movedFiles`.

## Validation

After applying changes:

```sh
git diff --check
rg -n "note-mentat:related:start" -g '*.md' /path/to/vault
```

For generated-link validation, run the script again without `--apply`; it prints counts and generated-link errors.
