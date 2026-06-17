# Note Mentat

Note Mentat is a portable skill pack for organizing and understanding Markdown note vaults. It is optimized for Obsidian because wiki links create native backlinks, but it can work with any folder of Markdown notes.

The package installs multiple skills with the `note-mentat-` prefix. Install once, then invoke the specific skill you need.

Shared rules live under top-level `references/`, and shared code lives under top-level `scripts/`. Skill folders expose those resources through local `references/` and `scripts/` links so each installed skill can still resolve resources from its own directory.

## Install

Recommended install via [`vercel-labs/skills`](https://github.com/vercel-labs/skills):

```sh
npx skills add jjyr/note-mentat
```

List available skills before installing:

```sh
npx skills add jjyr/note-mentat --list
```

## Skills

### `note-mentat-index`

Create or refresh generated vault indexes without moving source notes.

Use it to update:

- `Home.md`
- category indexes under `Indexes/`
- short-note collections under `Collections/`
- reciprocal wiki links between source notes, indexes, collections, and nearby notes

```text
Use $note-mentat-index on this Obsidian vault.
```

The agent decides language, taxonomy, category assignments, related notes, and fragments from the scan inventory, then the script applies the plan.

### `note-mentat-reorg`

Index the vault, then reorganize source notes into category folders.

This mode changes file organization and links. If the vault is a clean git repo, it can apply directly. If the vault is dirty or not under git, the skill warns the user to back up the vault or make a git commit, then waits for confirmation before applying.

```text
Use $note-mentat-reorg on this Markdown note folder.
```

### `note-mentat-schedule`

Set up, inspect, pause, resume, stop, or cancel scheduled indexing.

This skill requires an agent harness that can create or manage scheduled jobs. Use it in environments such as Codex App or Claude Code when they expose native Automations or scheduling support.

```text
Use $note-mentat-schedule to set up scheduled indexing for this vault.
Use $note-mentat-schedule to cancel scheduled indexing for this vault.
```

The skill asks for cadence, wall-clock time, and timezone before creating anything. For stop or cancel requests, it finds the matching scheduled job and asks for confirmation before disabling or deleting it. Scheduled jobs should run `$note-mentat-index`, not `$note-mentat-reorg`, unless you explicitly request reorganization on a schedule.

### `note-mentat-read`

Read existing `Home.md`, `Indexes/`, and `Collections/` to help an agent understand a vault before editing.

```text
Use $note-mentat-read to summarize this vault from its indexes.
```

### `note-mentat-idea`

Derive a new idea from the existing vault. Give a scope when useful, such as a new blog post, research direction, project concept, game idea, or essay outline.

```text
Use $note-mentat-idea to find one idea worth continuing from this vault.
Use $note-mentat-idea to propose a new blog post from this vault.
```

The skill reads generated indexes first, then follows relevant source notes. It cites source notes and separates evidence from inference.

## Quick Start

```text
$note-mentat-index # index all vault
$note-mentat-schedule setup weekly indexing every Monday at 2pm
```
