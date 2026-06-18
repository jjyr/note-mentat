# Note Mentat Vault Format

Use this reference when indexing, reading, reorganizing, or deriving ideas from a Note Mentat vault.

## Responsibility Split

Python handles cheap deterministic work:

- scanning Markdown files.
- caching state in `.note-mentat/state.json`.
- calling DeepSeek for changed note summaries and keywords through `llm-plan`.
- headings, first line, link, backlink, fragment, and sensitive signals.
- plan validation.
- rendering generated Markdown from the plan.
- moving files, deleting merged source fragments, rewriting moved links, cleaning broken links, and removing empty directories.

DeepSeek handles changed-note semantic extraction:

- one-sentence summary.
- keywords.
- suggested category.

The LLM agent or `llm-plan` handles semantic planning:

- output language and labels.
- taxonomy, category names, descriptions, and boundary rules.
- assigning files to categories and collections.
- deciding related notes when needed.
- deciding fragments from deterministic fragment signals and merge candidates.
- deciding whether taxonomy should stay, split, merge, or expand.

Principle: signals scale; LLM explains, names, and decides.

## Generated Layout

Note Mentat may create or refresh:

- `Home.md` or the `home.path` from the plan.
- category index pages from `taxonomy.categories[].index_path`.
- collection pages from `taxonomy.collections[].path`.
- source note related blocks bounded by Note Mentat markers.
- optional merge target pages from `merge_actions`.
- `.note-mentat/inventory.json` from scan.
- `.note-mentat/state.json` after apply.
- `.note-mentat/plan.json` authored by `llm-plan` or the agent.

Note Mentat now requires the vault to be inside a git work tree. `scan` uses git status for changed/deleted source Markdown, and `llm-plan` uses git diff for modified notes. Apply commands create a git commit by default.

## First Run

A vault is probably uninitialized when `.note-mentat/state.json` is missing and no source note contains `note-mentat:related:start`.

First-run flow:

1. Add `.note-mentat/` to `.gitignore` when desired.
2. Ensure the vault is a git repo.
3. Run `llm-plan`.
4. Apply `index` or `reorg` with `--plan-file`.

This is not a dry-run requirement. `note-mentat-index` can apply directly after initialization flow.

## Plan Contract

Agent writes `.note-mentat/plan.json`.

```json
{
  "plan_version": 1,
  "scope": {
    "changed_paths": ["new.md"],
    "deleted_paths": [],
    "affected_paths": ["related.md"],
    "full_rebuild": false,
    "taxonomy_changed": false
  },
  "labels": {
    "related_heading": "关联",
    "home": "Home",
    "index": "主题",
    "collection": "聚合",
    "related_notes": "相关笔记"
  },
  "home": {
    "path": "Home.md",
    "title": "Home",
    "body": "Agent chosen overview."
  },
  "taxonomy": {
    "categories": [
      {
        "id": "ai_automation",
        "title": "AI 与自动化",
        "description": "AI 工具、Agent、自动化工作流。",
        "index_path": "Indexes/AI 与自动化.md",
        "destination_dir": "AI 与自动化",
        "related_category_ids": ["technical"],
        "include_rules": ["讨论 AI 工具或 Agent 工作流"],
        "exclude_rules": ["只讨论金融投资而不讨论产品或工作流"]
      }
    ],
    "collections": [
      {
        "id": "ai_fragments",
        "title": "AI 碎片",
        "path": "Collections/AI 碎片.md",
        "description": "短笔记和未成熟想法聚合。",
        "category_ids": ["ai_automation"]
      }
    ]
  },
  "files": {
    "new.md": {
      "category_id": "ai_automation",
      "secondary_category_ids": ["technical"],
      "related_paths": ["related.md"],
      "is_fragment": true,
      "collection_id": "ai_fragments",
      "snippet": "Agent chosen summary.",
      "destination_name": "new.md",
      "move": false
    }
  },
  "merge_actions": [
    {
      "target_path": "AI 与自动化/Agent 工作流.md",
      "source_paths": ["a.md", "b.md"],
      "mode": "link_summary"
    }
  ],
  "fragment_merge_actions": [
    {
      "collection_id": "ai_fragments",
      "target_path": "Collections/AI 碎片.md",
      "source_paths": ["new.md"],
      "delete_sources": true
    }
  ],
  "llm_summaries": {
    "<sha256>": {
      "path": "new.md",
      "sha256": "<sha256>",
      "summary": "一句话摘要。",
      "keywords": ["关键词"],
      "suggested_category": {
        "id": "ai_automation",
        "title": "AI 与自动化",
        "description": "AI 工具、Agent、自动化工作流。",
        "is_existing": true
      }
    }
  }
}
```

`labels` is optional. Use it when the generated Home, indexes, collections, and related blocks should be in a specific language. If omitted, the script falls back to neutral English labels. The agent should set labels when user language or vault language is clear.

## Scope Rules

- `changed_paths`: exactly the current paths scan marked `new`, `modified`, or `moved_candidate`.
- `deleted_paths`: exactly the paths scan marked deleted.
- `affected_paths`: unchanged files the agent wants to refresh because taxonomy, related notes, or merge targets require it.
- `full_rebuild`: allow all persisted assignments to be regenerated and all listed files to move.
- `taxonomy_changed`: allow Home, index, and collection pages to refresh even when source files did not change.
- `files[path].move`: optional. Use `true` only when an unchanged affected file should move. New and modified files move by default during `reorg`.

If scan returns `requiresPlan: false`, do not write a new plan unless the user asked for taxonomy review.

## Home Page

Home is rendered from plan data.

Expected shape:

- H1 from `home.title`.
- `home.body`.
- category list with links to every category index.
- collection list with links to every collection page.
- coverage counts for source notes, categories, and fragments.

The agent owns the language and wording in `home.body`, taxonomy titles, descriptions, and optional labels.

## Category Index Pages

Each `taxonomy.categories[]` produces `index_path`.

Expected shape:

- H1 from category title.
- description quote.
- Home link and source-note count.
- collection links for collections attached to this category.
- non-fragment note links with snippets.
- fragment links with snippets.
- related category links.
- include and exclude rules.

Category membership comes only from `files` plus persisted assignments in `.note-mentat/state.json`.

## Collection Pages

Each `taxonomy.collections[]` produces `path`.

Expected shape:

- H1 from collection title.
- description quote.
- Home link and fragment count.
- category links.
- one section per assigned fragment.
- snippet chosen by the agent.
- category index link for each fragment.
- one section per merged fragment with source path, SHA, keywords, summary, and copied original body.

Sensitive snippets are an agent decision. If a note may be private, link only and use a safe snippet such as "Sensitive note: link only."

## Source Related Block

Source notes keep their original body. Note Mentat only owns generated related blocks:

```md
## Related

<!-- note-mentat:related:start -->
- Home: [[Home|Home]]
- Index: [[Indexes/Topic|Topic]]
- Related indexes: [[Indexes/Other|Other]]
- Collection: [[Collections/Topic Fragments|Topic Fragments]]
- Related notes: [[Some Note]], [[Other Note]]
<!-- note-mentat:related:end -->
```

The heading and labels come from `plan.labels`. Only edit content between markers.

## Merge Actions

`merge_actions` create or update a generated merge-source block in `target_path`.

Supported mode in v1:

- `link_summary`: add links to source notes and snippets; do not delete source notes.

## Fragment Merge Actions

`fragment_merge_actions` are applied by `reorg`, not `index`.

- `collection_id`: collection that owns the merged fragments.
- `target_path`: generated collection page path.
- `source_paths`: source Markdown fragments to merge.
- `delete_sources`: when `true`, delete source files after rendering the collection. Git tracks the deletion.

Only same-collection fragments should be merged. Sensitive fragments must stay as source notes.

## Link Rules

- Prefer Obsidian wiki links in generated pages and related blocks.
- Use path-style wiki targets without `.md`: `[[Indexes/Topic|Topic]]`.
- Use aliases for long paths or localized titles.
- Generated links must point to existing files after apply.
- `reorg` removes all broken wiki links and Markdown `.md` links after moving, preserving visible text.
- `index` removes generated references to deleted notes by rebuilding pages and related blocks from the plan and persisted assignments.

## Incremental Rules

- No changed source files in git status and no requested taxonomy review means no new plan.
- `llm-plan` calls DeepSeek only for changed files whose SHA is not already in `llm_summaries`; modified notes send git diff, new notes send full Markdown.
- New files may be assigned and moved without reprocessing unchanged files.
- Unchanged files may be edited only when included in `affected_paths` or `full_rebuild` is true.
- Unchanged files move only when `full_rebuild` is true or the file is in `affected_paths` and `files[path].move` is true.
- Taxonomy-only changes use `taxonomy_changed: true`.
- Deleted files are removed from persisted assignments and regenerated indexes.

## State

Current state version is not backward-compatible with earlier versions. Older state files are ignored and rebuilt.

State contains:

- last scanned source file stats and hashes.
- taxonomy, labels, Home settings, and assignments.
- `llm_summaries`: cached DeepSeek outputs keyed by file SHA.
- `merged_fragments`: deleted-source fragment records used to re-render collection pages.

## Reorg Destination

Default:

```text
<category.destination_dir>/<destination_name>
```

With `--move-root DIR`:

```text
DIR/<category.destination_dir>/<destination_name>
```

The agent chooses abstract `category_id`; Python resolves it to `destination_dir`.
