# blastmap

`blastmap` maps the likely **blast radius** of a change set from git diffs, so you can focus testing and review where it matters most.

## Implemented capabilities

- Builds **dependency + call-path impact maps** from changed code.
- Ranks likely affected **tests** and **packages/modules**.
- Flags likely **non-code impact** in docs, config, schema, and migration files.
- Resolves **CODEOWNERS** matches and suggests likely reviewers.
- Produces report output for:
  - **Markdown** (for artifacts/docs)
  - **PR comment** text (for pasting/posting in reviews)

## CLI workflows

### `blastmap analyze`
Use for quick impact analysis in terminal or JSON form.

- Terminal summary: default output
- JSON summary: use JSON mode for automation/integrations

### `blastmap report`
Use to generate shareable reports.

- Markdown report output
- PR-comment formatted output

## Input modes

You can provide changes in either style:

1. **Git refs** with `--base` and `--head`
2. **Explicit files** with repeated `--changed-file` flags

## Examples

```bash
# Analyze all changes between two refs (human-readable terminal summary)
blastmap analyze --base origin/main --head HEAD

# Analyze an explicit change list (JSON for CI parsing)
blastmap analyze \
  --changed-file src/payments/service.py \
  --changed-file src/payments/client.py \
  --changed-file migrations/2026_04_add_invoice_index.sql \
  --json

# Generate a markdown report from ref diff
blastmap report --base origin/main --head HEAD --format markdown

# Generate PR-comment text from explicit changed files
blastmap report \
  --changed-file docs/architecture/payments.md \
  --changed-file config/payments.yml \
  --format pr-comment
```

## Error behavior (brief)

- Missing/invalid refs or unreadable changed files return a **non-zero exit** with a clear error message.
- If no effective changes are found, the CLI reports that nothing can be analyzed.
- Invalid argument combinations (for example, conflicting/missing inputs) fail fast with usage guidance.
