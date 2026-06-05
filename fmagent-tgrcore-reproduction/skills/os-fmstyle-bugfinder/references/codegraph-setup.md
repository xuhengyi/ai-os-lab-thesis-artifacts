# CodeGraph Setup

This skill is designed to use `colbymchenry/codegraph` as the first project
understanding layer.

## Install

Use one of the official installation paths:

```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh | sh

# Or with Node.js
npx @colbymchenry/codegraph
npm i -g @colbymchenry/codegraph
```

## How The Skill Uses It

The skill runs:

```bash
codegraph init -i <target_repo>
codegraph status <target_repo>
codegraph files <target_repo> --format tree --max-depth 4
codegraph context "<OS bug audit task>" --format markdown --max-nodes 120
codegraph query syscall --limit 40
```

These outputs become `codex_fmstyle/codegraph-context.md` and
`codex_fmstyle/codegraph-context.json`.

## Modes

```bash
FMSTYLE_CODEGRAPH_MODE=auto      # default: use codegraph if present, else fallback
FMSTYLE_CODEGRAPH_MODE=required  # fail if codegraph is missing
FMSTYLE_CODEGRAPH_MODE=off       # force bundled fallback graph
```

When the fallback graph is used, report it as weaker evidence because it comes
from local extracted caller/callee slices rather than CodeGraph's full index.
