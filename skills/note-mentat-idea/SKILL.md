---
name: note-mentat-idea
description: Use when deriving a new idea from an existing Markdown note vault. The user may specify a scope such as a blog post, research direction, product concept, game idea, essay outline, or next project worth exploring.
---

# Note Mentat Idea

Derive a new idea from the user's existing knowledge base. Read first, synthesize second, and cite the source notes that shaped the idea.

## Workflow

1. Read repository-local `AGENTS.md` or `CLAUDE.md` first when present.
2. Identify the vault root. If unclear, use the current working directory.
3. Clarify scope only when needed. Useful scopes include:
   - a new blog post
   - a research direction worth continuing
   - a project or product idea
   - a game or creative concept
   - an essay outline or argument
4. Read the shared vault format reference at [../note-mentat-index/references/vault-format.md](../note-mentat-index/references/vault-format.md) before interpreting generated pages.
5. Read generated navigation first:
   - `Home.md`
   - relevant `Indexes/*.md`
   - relevant `Collections/*.md`
6. Read only source notes needed to support the requested scope. Prefer notes linked from indexes and nearby-note blocks.
7. Infer the vault's main language from generated pages and answer in that language unless the user asks otherwise.
8. Produce one strong idea by default. Offer alternatives only if the user asks for options.
9. Cite exact note paths or wiki links that support the idea.

## Synthesis Rules

- Combine existing notes instead of inventing from nowhere.
- Make the idea specific enough to act on.
- Explain why this idea follows from the vault.
- Separate evidence from inference.
- If source notes conflict, call out the tension and use it as part of the idea.
- Avoid copying sensitive note content. Link sensitive notes only.

## Output

Default shape:

- `Idea`: one-sentence core.
- `Why now`: why the vault suggests this is worth doing.
- `Source trail`: notes that led to it.
- `Angle`: what makes it non-obvious.
- `Next step`: concrete first action.

For blog posts, include a title and outline. For research ideas, include a question, hypothesis, and reading or experiment plan. For project ideas, include user, problem, smallest prototype, and risk.
