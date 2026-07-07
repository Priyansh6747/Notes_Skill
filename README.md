# PDF Skill

PDF notes generation skill for OpenClaw agents — produces polished, study-ready PDFs from notes-as-code.

## Install

```bash
uv sync
```

`poppler-utils` is required for PDF-to-PNG previews:

```bash
# Debian/Ubuntu
sudo apt install poppler-utils
# Arch
sudo pacman -S poppler
```

## Usage

### Scaffold a run

```bash
uv run python runner.py init --name dp_notes
# → creates workspace/run1/content.py
```

### Edit content.py

Write notes as a sequence of helper calls. See `func.md` for all available snippets.

```python
from notes_kit import *

def build(story, kit, STYLES):
    kit.add_title_block(story, "Dynamic Programming", "Patterns and complexity")
    kit.add_heading(story, "Overview", level=1)
    kit.add_paragraph(story, "DP solves problems by combining overlapping subproblems.")
    kit.add_bullets(story, [
        "<b>Optimal substructure</b> — built from optimal sub-solutions",
        "<b>Overlapping subproblems</b> — same subproblem recurs",
    ])
    kit.add_code(story, "dp[i] = max(dp[i-1], dp[i-2] + arr[i])", language="python")
    kit.add_callout(story, "Define state + transition before coding.", kind="tip")
```

### Build PDF

```bash
uv run python runner.py build \
    --content workspace/run1/content.py \
    --out workspace/run1/notes.pdf \
    --title "Dynamic Programming" \
    --subtitle "Core patterns" \
    --preview
```

JSON output on stdout:
```json
{
  "success": true,
  "pdf_path": "workspace/run1/notes.pdf",
  "pages": 4,
  "previews": ["workspace/run1/preview_p1.png", "workspace/run1/preview_p2.png"],
  "warnings": [],
  "errors": []
}
```

### Validate layout

```bash
uv run python runner.py validate --pdf workspace/run1/notes.pdf
```

Returns issues like orphan headings, code overflow, empty pages.

## Architecture

- `notes_kit.py` — all rendering code (design tokens, styles, helpers, footer canvas)
- `runner.py` — CLI with `init`, `build`, `validate` subcommands
- `func.md` — snippet library for agents (copy verbatim, edit strings only)
- `plan.md` — full architecture, agent workflow, validation heuristics
- `schemas/generate_spec.py` — Pydantic models for JSON contracts
- `workspace/` — sandbox; one subdir per generation run
