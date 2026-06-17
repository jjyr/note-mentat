# Note Mentat Script Usage

Use this reference for exact `scripts/organize_notes.py` commands. The script is deterministic support code only: it scans, caches, validates, renders, moves files, rewrites links, and cleans broken links. The LLM agent owns language, taxonomy, classification, related-note decisions, fragment membership, and merge decisions.

## Commands

Scan the vault and write inventory for the agent:

```sh
python3 <installed skill>/scripts/organize_notes.py scan /path/to/vault --output .note-mentat/inventory.json
```

If scan returns `requiresPlan: false`, stop and report no changes. If a taxonomy review is explicitly desired despite no file changes:

```sh
python3 <installed skill>/scripts/organize_notes.py scan /path/to/vault --output .note-mentat/inventory.json --taxonomy-review
```

Apply index changes from an agent-authored plan:

```sh
python3 <installed skill>/scripts/organize_notes.py index /path/to/vault --plan-file .note-mentat/plan.json --apply
```

Apply reorganization from an agent-authored plan:

```sh
python3 <installed skill>/scripts/organize_notes.py reorg /path/to/vault --plan-file .note-mentat/plan.json --apply
```

For dirty or non-git vaults, use this only after the user explicitly accepts reorg risk:

```sh
python3 <installed skill>/scripts/organize_notes.py reorg /path/to/vault --plan-file .note-mentat/plan.json --apply --confirm-reorg-risk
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
- `--max-chars N`: cap body text used for token and keyword signal extraction. Default `0` means full note.
- `--taxonomy-review`: force `scan` to return `requiresPlan: true`.
- `--no-cache`: ignore prior `.note-mentat/state.json` while scanning.
- `--move-root DIR`: optional wrapper dir for `reorg`; default `.` means category folders live directly under the vault root.
- `--confirm-reorg-risk`: allow `reorg --apply` on dirty or non-git vaults after explicit user confirmation.

There is no `--language` and no built-in classifier. Put language, labels, taxonomy, and assignments in the plan.

## Scan Output

`scan` compares current source Markdown against `.note-mentat/state.json`. It writes `.note-mentat/inventory.json` when `--output` is provided.

For each source note it emits:

- `status`: `new`, `modified`, `deleted`, `unchanged`, or `moved_candidate`.
- file stats: `path`, `mtime_ns`, `size`, `sha256`, character and non-empty line counts.
- text signals: `headings`, `first_line`, `tokens`, `keyword_candidates`.
- graph signals: resolved/unresolved wiki and Markdown links, backlinks.
- risk/shape signals: `fragment_candidate`, `sensitive`.
- `similarity_candidates`: token-overlap candidates for agent review.

`requiresPlan: false` means no source file changed since the last successful apply and no taxonomy review was requested.

## Plan Apply

`index` and `reorg` consume only `.note-mentat/plan.json`; they never invent categories, language, or file assignments.

Validation rejects:

- unknown `category_id`, `collection_id`, `related_category_ids`, `related_paths`, and merge source paths.
- absolute paths, `..`, unsafe directories, and non-Markdown source paths.
- destination collisions.
- plans whose `scope.changed_paths` or `scope.deleted_paths` disagree with scan.
- moving unchanged files unless the path is in `scope.affected_paths` with `files[path].move: true`, or `scope.full_rebuild` is true.
- state assignments whose category or collection no longer exists in the new taxonomy.

No-op plan rule: if `files` is empty, `scope.changed_paths` is empty, `scope.deleted_paths` is empty, and `scope.taxonomy_changed` is false, the script returns a no-op summary.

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
- removes all broken wiki links and Markdown `.md` links, preserving visible text.
- removes empty directories bottom-up.
- never removes the vault root, `.git`, `.obsidian`, `.trash`, `node_modules`, `.note-mentat`, `Indexes`, or `Collections`.
- reports `movedFiles`, `removedLinks`, and `removedDirs`.

## State

Successful `index --apply` and `reorg --apply` write `.note-mentat/state.json`. This is not user content and should be git-ignored.

State contains:

- last scanned file stats and hashes.
- Home path and labels.
- taxonomy categories and collections.
- persisted file assignments.
- plan hash and update timestamp.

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
