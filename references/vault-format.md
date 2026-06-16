# Note Mentat Vault Format

Use this reference when writing, reading, moving, or deriving ideas from a Note Mentat indexed vault.

## Generated Layout

Note Mentat creates or refreshes these generated areas:

- `Home.md`: vault overview and entry point.
- `Indexes/*.md`: topic index pages.
- `Collections/*.md`: short-note collection pages.
- Source note `## Related` or `## 关联` blocks bounded by Note Mentat markers.
- `.note-mentat/cache.json`: analysis cache. This should be ignored by git.

Do not treat `.note-mentat/cache.json` as user content.

## First-Run Initialization

A vault has probably not been indexed before when `.note-mentat/cache.json` is missing and source notes do not contain `note-mentat:related:start`.

On first run:

1. If the vault is under git, make sure `.note-mentat/` is listed in `.gitignore`.
2. Recommend a git commit or backup before the first index pass because many related blocks and generated pages may change.

This is an initialization prompt, not a dry-run requirement.

## Home Page

`Home.md` summarizes the whole vault in the vault's main language.

Expected sections:

- Title: `# Home`
- Quote line explaining that this is the generated vault overview.
- Intro paragraph describing non-destructive organization.
- Content map:
  - one wiki link per topic index
  - each entry includes the topic description
- Fragment collections:
  - link to the fragment overview page
  - links to each collection page
- Organization rules:
  - new notes link to closest topic index
  - short notes link to fragment collection
  - mature fragments can become standalone notes
  - sensitive notes are linked, not copied
- Coverage:
  - source Markdown files
  - topic indexes
  - short fragments

## Topic Index Pages

`Indexes/<Topic>.md` groups notes by primary theme.

Expected sections:

- Title: `# <Topic>`
- Quote line with topic description.
- Metadata bullets:
  - Home link
  - fragment collection link
  - note count
- Main notes:
  - wiki links to non-fragment notes
  - short snippet per note
- Fragments:
  - wiki links to short notes
  - short snippet per note
- Related indexes:
  - wiki links to nearby or configured topic indexes

## Collection Pages

`Collections/<Topic> Fragments.md` or localized equivalents collect short notes.

Expected sections:

- Title: collection name.
- Quote line explaining that original notes are preserved.
- Metadata bullets:
  - Home link
  - fragment count
- Indexes:
  - topic index links that feed this collection
- Collected fragments:
  - heading per fragment using a wiki link
  - short snippet when safe
  - topic index link

Sensitive notes must be linked only. Do not copy sensitive snippets.

## Fragment Overview

`Collections/Fragment Overview.md` or localized equivalent links all fragment collections.

Expected sections:

- Title.
- Home link.
- fragment count.
- list of collection links.
- promotion rules for turning fragments into fuller notes.

## Source Note Related Block

Source notes keep their original body. Note Mentat only owns the generated related block:

```md
## Related

<!-- note-mentat:related:start -->
- Home: [[Home|Home]]
- Index: [[Indexes/Topic|Topic]]
- Related indexes: [[Indexes/Other|Other]]
- Collection: [[Collections/Topic Fragments|Topic Fragments]]
- Nearby notes: [[Some Note]], [[Other Note]]
<!-- note-mentat:related:end -->
```

Chinese vaults use localized labels such as `## 关联`, `主题`, `相关主题`, `聚合`, and `相似笔记`.

Only edit content between:

```md
<!-- note-mentat:related:start -->
<!-- note-mentat:related:end -->
```

Do not rewrite the user's original note body.

## Link Rules

- Prefer Obsidian wiki links.
- Use path-style targets without `.md`: `[[Indexes/Topic|Topic]]`.
- Use aliases when the target path is long or localized.
- Generated links should point to existing files.
- Generated links should be refreshed when files disappear.
- Manual user-written broken links should be reported, not removed, unless the user explicitly asks.

## Classification Rules

- Classify from path, filename, headings, and body.
- Choose output language before choosing default labels and topic names. Priority: explicit user request, primary language of existing `Home.md`, primary language of source filenames and folder names, then English.
- A short fragment is fewer than 5 non-empty lines or fewer than 300 characters.
- Similar notes use lightweight token overlap from path, filename, body, primary theme, and related themes.
- Cache validity uses mtime, size, config hash, language, and token extraction limit.
