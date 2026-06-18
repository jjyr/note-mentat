# Note Mentat Script Usage

Use this reference for exact `scripts/organize_notes.py` commands. The script requires git, uses git status/diff for incremental changes, calls DeepSeek for changed note summaries, caches LLM summaries, validates plans, renders generated pages, moves files, deletes merged fragments, rewrites links, cleans broken links, and commits apply results by default.

## Commands

Scan the vault and write inventory for the agent:

```sh
python3 <installed skill>/scripts/organize_notes.py scan /path/to/vault --output .note-mentat/inventory.json
```

If scan returns `requiresPlan: false`, stop and report no changes. If a taxonomy review is explicitly desired despite no file changes:

```sh
python3 <installed skill>/scripts/organize_notes.py scan /path/to/vault --output .note-mentat/inventory.json --taxonomy-review
```

Create a plan from changed notes using DeepSeek summaries:

```sh
DEEPSEEK_API_KEY=... python3 <installed skill>/scripts/organize_notes.py llm-plan /path/to/vault --output .note-mentat/plan.json
```

Apply index changes from an agent-authored plan:

```sh
python3 <installed skill>/scripts/organize_notes.py index /path/to/vault --plan-file .note-mentat/plan.json --apply
```

Apply reorganization from an agent-authored plan:

```sh
python3 <installed skill>/scripts/organize_notes.py reorg /path/to/vault --plan-file .note-mentat/plan.json --apply
```

Optional wrapper for moved notes:

```sh
python3 <installed skill>/scripts/organize_notes.py reorg /path/to/vault --plan-file .note-mentat/plan.json --move-root Organized --apply
```

Schedule mode does not create jobs by itself. It prints instructions for `note-mentat-schedule`.

```sh
python3 <installed skill>/scripts/organize_notes.py schedule /path/to/vault
```

## Options

- `--output PATH`: scan inventory path. Relative paths are under the vault root.
- `--plan-file PATH`: required for `index` and `reorg`.
- `--apply`: write changes. Without it, report dry-run summary.
- `--no-commit`: skip the default git commit after `index --apply` or `reorg --apply`.
- `--commit-message TEXT`: commit message for the default apply commit. Default: `note-mentat reindex`.
- `--max-chars N`: cap body text sent to DeepSeek during `llm-plan`. Default `0` means full note.
- `--taxonomy-review`: force `scan` to return `requiresPlan: true`.
- `--no-cache`: ignore prior `.note-mentat/state.json` while scanning.
- `--move-root DIR`: optional wrapper dir for `reorg`; default `.` means category folders live directly under the vault root.

DeepSeek configuration:

- `DEEPSEEK_API_KEY`: required only when `llm-plan` needs uncached summaries.
- `DEEPSEEK_BASE_URL`: optional, defaults to `https://api.deepseek.com`.
- `DEEPSEEK_MODEL`: optional, defaults to `deepseek-v4-flash`.

`llm-plan` skips DeepSeek entirely when git reports no changed or deleted Markdown files. It also reuses `.note-mentat/state.json` `llm_summaries` entries by file SHA.

## Scan Output

`scan` reads git status for source Markdown changes. It writes `.note-mentat/inventory.json` when `--output` is provided. State is not used for change detection except that a missing or old state version causes the first run to treat all current source Markdown as new.

For each source note it emits:

- `status`: `new`, `modified`, `deleted`, `unchanged`, or `moved_candidate`.
- file stats: `path`, `mtime_ns`, `size`, `sha256`, character and non-empty line counts.
- text signals: `headings`, `first_line`.
- graph signals: resolved/unresolved wiki and Markdown links, backlinks.
- risk/shape signals: `fragment_candidate`, `sensitive`.

`requiresPlan: false` means git reports no source Markdown changes and no taxonomy review was requested.

## Plan Apply

`index` and `reorg` consume only `.note-mentat/plan.json`; `llm-plan` is the built-in path for creating that plan from DeepSeek summaries.

Validation rejects:

- unknown `category_id`, `collection_id`, `related_category_ids`, `related_paths`, and merge source paths.
- `fragment_merge_actions` with `delete_sources: true` under `index`; use `reorg`.
- absolute paths, `..`, unsafe directories, and non-Markdown source paths.
- destination collisions.
- plans whose `scope.changed_paths` or `scope.deleted_paths` disagree with scan.
- moving unchanged files unless the path is in `scope.affected_paths` with `files[path].move: true`, or `scope.full_rebuild` is true.
- state assignments whose category or collection no longer exists in the new taxonomy.

No-op plan rule: if `files` and `fragment_merge_actions` are empty, `scope.changed_paths` is empty, `scope.deleted_paths` is empty, and `scope.taxonomy_changed` is false, the script returns a no-op summary.

## Reorg Rules

Reorg destination:

```text
<category.destination_dir>/<destination_name>
```

With `--move-root DIR`:

```text
DIR/<category.destination_dir>/<destination_name>
```

`reorg` moves only paths listed in `plan.files` that are new/modified, explicitly marked with `move: true` while also in `scope.affected_paths`, or covered by `scope.full_rebuild`.

After moving, `reorg`:

- rewrites path-style wiki links and Markdown `.md` links for moved files.
- deletes source fragments listed in `fragment_merge_actions` after copying their content into the collection page. Git tracks the deletion.
- removes all broken wiki links and Markdown `.md` links, preserving visible text.
- removes empty directories bottom-up.
- never removes the vault root, `.git`, `.obsidian`, `.trash`, `node_modules`, `.note-mentat`, `Indexes`, or `Collections`.
- reports `movedFiles`, `deletedFragments`, `removedLinks`, and `removedDirs`.
- creates a git commit after `--apply` by default. Use `--no-commit` to skip.

## State

Successful `index --apply` and `reorg --apply` write `.note-mentat/state.json`. This is not user content and should be git-ignored.

State contains:

- last scanned file stats and hashes for cache/state only, not diff decisions.
- Home path and labels.
- taxonomy categories and collections.
- persisted file assignments.
- cached DeepSeek summaries keyed by file SHA.
- merged fragment records with source path, summary, keywords, SHA, and copied body.
- plan hash and update timestamp.

State version changes are not backward-compatible. Older `.note-mentat/state.json` files are ignored and rebuilt.

## Validation Commands

Syntax check without pycache writes:

```sh
python3 -c "import ast, pathlib; ast.parse(pathlib.Path('scripts/organize_notes.py').read_text())"
```

Common vault checks:

```sh
git diff --check
rg -n "note-mentat:related:start" -g '*.md' /path/to/vault
```
