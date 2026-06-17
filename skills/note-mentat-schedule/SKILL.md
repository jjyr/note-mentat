---
name: note-mentat-schedule
description: Use when setting up, inspecting, pausing, resuming, stopping, or cancelling scheduled Note Mentat indexing for a Markdown note vault. It uses native Automations or reliable schedulers to run note-mentat-index after confirming schedule, cadence, and timezone.
---

# Note Mentat Schedule

Set up and manage recurring indexing for a note vault. Prefer `note-mentat-index` for scheduled work. Do not schedule `note-mentat-reorg` unless the user explicitly asks.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root.
3. Determine the requested operation: set up, inspect, update, pause, resume, stop, or cancel.
4. Prefer native agent Automations when present.
5. If native Automations are unavailable, use a reliable scheduler only when the environment supports it, such as cron, launchd, systemd timers, or GitHub Actions.
6. For create or update, ask the user to confirm cadence, wall-clock time, and timezone before creating or changing anything.
7. Scheduled task should run `note-mentat-index`; that skill scans first, creates a plan only when needed, applies indexing, validates generated links, and reports a summary.
8. For stop or cancel, locate the matching scheduled job, summarize what will be disabled or deleted, and ask for confirmation before mutating it.
9. If no scheduler is available, explain that scheduled indexing management is unavailable in the current environment and provide the manual index path.

## Codex App

When Codex App Automations are available, use the app automation tool. Create, update, pause, resume, or delete automations only after confirmation. The automation prompt should say:

```text
Use $note-mentat-index for this vault. Apply changes, validate generated wiki links, and report the summary.
```

## Other Agents

For Claude Code or other agents, use their native scheduling feature if present. If the agent has no scheduler, propose an OS scheduler command but do not install, change, stop, or delete it without explicit confirmation.
