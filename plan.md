# PDF Generation Skill — Master Plan

> Goal: a skill that lets **any** agent (even a weak/small model) produce polished, study-ready
> PDFs by **predefining all rendering code** up front. The agent only writes a short sequence
> of high-level function calls; it never touches `reportlab` primitives, never computes
> coordinates, never styles fonts. Like `dsa-judge`, the skill owns deterministic tooling; the
> agent owns reasoning & content.

---

## 0. Glossary & Conventions

- **Agent** = the LLM driver using the skill.
- **Skill** = the fixed Python toolkit (`notes_kit.py` + `runner.py`) that does the heavy lifting.
- **Story** = the ordered list of flowables ReportLab renders top-to-bottom.
- **Flowable** = any reportable unit (paragraph, table, image, spacer, divider, page break).
- **Kit** = the reusable function library (`add_heading`, `add_bullets`, `add_code`, ...).
- **Run folder** = a unique working directory per generation (`workspace/run<id>/`) holding
  `content.py` (the agent-authored notes-as-code), the produced `notes.pdf`, and Preview PNGs.
- **notes-as-code** paradigm: notes are a *sequence of function calls*, mirroring the §9 Quick
  Reference table. The agent never freehands layout.

Hard rules copied from the guide (must-honor):
1. Use **Base14 fonts by default** (Helvetica / Helvetica-Bold / Courier) so it works offline.
   Custom `.ttf` registration is optional and must gracefully fall back to Base14.
2. **Never use Unicode sub/super glyphs** (₀ ²). Use `<sub>`/`<super>` inline XML tags.
3. **Escape `&`, `<`, `>`** before inserting code into a `Paragraph` (else markup breaks).
4. **Always visually validate** the first 1–2 pages before presenting the PDF.
5. Notes flowables are *single-column* via `SimpleDocTemplate` unless multi-column extension is
   explicitly opted in.
6. Inline tags supported in any `Paragraph` text: `<b> <i> <u> <sub> <super> <font color> <br/>`.
7. Tables don't accept raw strings for rich content; pass `Paragraph` flowables per cell.

---

## 1. High-Level Architecture

```
PDF_Skill/
├── SKILL.md                 # Standard skill metadata (name, description, license, triggers)
├── plan.md                  # This file (architecture + step-by-step recipe).
├── func.md                  # Snippet library the agent copies from verbatim (no improvisation).
├── pyproject.toml
├── runner.py                # CLI entry the agent calls: python3 runner.py build <content.py> --out
├── notes_kit.py             # ALL predefined rendering code (design tokens, styles, helpers).
├── schemas/
│   └── generate_spec.py     # Pydantic contract for the build command's input + output JSON.
├── workspace/               # sandbox; one subdir per run. Created by runner.
│   └── run<id>/
│       ├── content.py       # agent-authored notes-as-code (calls into notes_kit).
│       ├── notes.pdf        # produced artifact.
│       └── preview_p1.png   # validation screenshot.
└── main.py                  # legacy; unused by skill (kept for uv bootstrap parity).
```

**Boundary (mirror of dsa-judge's separation):**
- *Agent owns:* parsing source material, outlining, choosing which kit functions to call, writing
  the inline text, picking callout kinds, running the `runner.py` CLI, parsing the JSON output,
  and iteratively fixing `content.py` from preview feedback.
- *Skill owns:* design tokens, paragraph styles, all helper functions, document assembly, font
  registration, page numbers/footer canvas, preview rendering, JSON reporting, validation of
  common layout bugs (overflow/empty pages/orphan headings).

The agent never imports `reportlab` directly. It only imports `notes_kit` and calls its helpers.

---

## 2. Skill Contract (Agent ⇄ Skill)

This must mirror the dsa-judge cadence: a clean JSON contract on `stdout`, file-based inputs.

### 2.1 Build command

```
python3 runner.py build --content workspace/run<X>/content.py \
                        --out    workspace/run<X>/notes.pdf \
                        --title  "Dynamic Programming" \
                        --subtitle "Core patterns" \
                        --preview
```

Options:
- `--content`  (required) path to a `.py` file that, when imported, exposes
  `build(story, kit, STYLES)` (the agent's notes-as-code function).
- `--out`      (required) output `.pdf` path.
- `--title`    document title (also used by footer canvas).
- `--subtitle` subtitle under the title block.
- `--preview`  flag: also render first 2 pages to PNG alongside the PDF.
- `--theme`    optional: `light` (default) | `dark` (extension hook, see §10 of guide).

### 2.2 JSON output on `stdout`

Success:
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

Failure (e.g. content.py import error, platypus exception, overflow flagged):
```json
{
  "success": false,
  "pdf_path": null,
  "pages": 0,
  "previews": [],
  "warnings": [],
  "errors": [
    "ImportError: 'add_paragraph' is not defined in content.py",
    "Hint: did you import notes_kit? Use `from notes_kit import *`."
  ]
}
```

### 2.3 Validate command (optional second pass)

```
python3 runner.py validate --pdf workspace/run<X>/notes.pdf
```

Returns JSON listing detected issues that the agent should fix in `content.py` (text touching
margins, code blocks wider than the frame, orphan headings at page bottom, empty trailing page):

```json
{
  "success": true,
  "issues": [
    {"kind": "orphan_heading", "page": 3, "severity": "warn",
     "detail": "H2 at page bottom with no body text following. Wrap with add_keep_together."},
    {"kind": "code_overflow", "page": 4, "severity": "error",
     "detail": "Code block wider than content frame (line 17)."}
  ]
}
```

Agent should parse `issues`, react only to `severity: error`, and loop repair.

---

## 3. Modules — Detailed Responsibilities

### 3.1 `notes_kit.py` (the heart of the skill)

Single self-contained module. Sections, in order:
1. Default **font registration** (Base14 fallback + optional custom fonts via env var
   `PDF_SKILL_FONTS_DIR`).
2. **Design tokens** (the color palette + font names + page constants).
3. **`build_styles()`** that returns the `ParagraphStyle` dict — single source of truth.
4. **Footer canvas** `NotesCanvas(canvas.Canvas)` for page numbers + running title.
5. **All `add_*` helpers** exactly matching the §9 Quick Reference table. Each helper:
   - takes `story` as first arg,
   - mutates `story` in place (no return value, keeps call site simple),
   - is **self-explanatory by name** so a weak model can guess its purpose,
   - has a one-line docstring.
6. **`generate_notes_pdf(output_path, title, subtitle, build_content_fn, theme="light")`** — the
   assembly entry used by `runner.py`.
7. Export everything via `__all__` so the agent can `from notes_kit import *` safely.

Hard requirement: `notes_kit.py` must contain **zero** print statements and zero side effects on
import (only definitions). All work happens inside `generate_notes_pdf`.

### 3.2 `runner.py`

`argparse` subcommands:
- `build`   — load content module dynamically, pluck `build` function, call
  `generate_notes_pdf(...)`, render previews with `pdf2image`, write output JSON.
- `validate`— open the PDF with `pdfplumber`/`pypdf`, scan pages for the heuristics in §5.
- `init`    — scaffold a `workspace/run<N>/content.py` from a small template (optional but
  handy for the agent's first step).

Implementation notes:
- Create `workspace/run<N>/` directories; refuse to overwrite an existing run without
  `--force`.
- Use `importlib.util.spec_from_file_location` to load the agent's `content.py`.
- Catch **all** exceptions during build; convert to `errors[]` entries with hints.
- Set `PYTHONPATH` so the content module can `from notes_kit import *` regardless of CWD.
- Previews: `convert_from_path(pdf, dpi=120)`; save `preview_p1.png`, `preview_p2.png`.
- Page count: read from `pypdf.PdfReader(pdf_path).pages`.

### 3.3 `schemas/generate_spec.py`

Pydantic models (export as JSON schema the agent can read for contracts):
- `BuildRequest`: `content_path`, `out_path`, `title`, `subtitle`, `theme`, `preview`.
- `BuildResponse`: `success`, `pdf_path`, `pages`, `previews`, `warnings[]`, `errors[]`.
- `Issue`: `kind`, `page`, `severity`, `detail`.
- `ValidateResponse`: `success`, `issues[]`.
Keep these minimal and self-documenting — they're documentation as much as code.

### 3.4 `SKILL.md`

Standard frontmatter pinning agent-trigger conditions:
```yaml
---
name: pdf-notes
description: Use this skill to generate polished, study-ready PDF notes ... (full description)
license: Personal use
---
```
Plus a short "How to use" section pointing the agent to `plan.md`, `func.md`, and listing
the exact `runner.py` invocations.

---

## 4. Agent Workflow (End-to-End Recipe for a Weak Model)

This is the canonical loop. Every step the agent must do, in order:

1. **Plan the outline** as nested bullets (H1 → H2 → H3 → content blocks). No code yet.
   The outline is the literal sequence of `add_*` calls it will emit.
2. **Init a run folder** if starting fresh:
   `python3 runner.py init --name twosum_notes` → creates `workspace/run<X>/content.py`
   stub that the agent edits.
3. **Open `func.md`** and copy the snippet matching each content block from the outline.
   Never improvise — only edit the *string arguments* of helpers. Do not write new helpers.
4. **Write `content.py`:** a single module that imports the kit and defines `build(story, kit,
   STYLES)`. Inside, call helpers in outline order on the shared `story` list.
5. **Build:**
   `python3 runner.py build --content <run>/content.py --out <run>/notes.pdf --title "..." --subtitle "..." --preview`
6. **Parse JSON.**
   - If `success == false`: read `errors[]`, fix `content.py`, go to step 5.
   - If `success == true`: open the preview PNGs (use the read tool) and inspect pages 1-2.
7. **Validate:**
   `python3 runner.py validate --pdf <run>/notes.pdf` → parse `issues[]`.
   - For every `severity: error`, fix `content.py` and go to step 5. Warnings are hints.
8. **Iterate** until validation is clean or only hints remain.
9. **Present** the final `notes.pdf` path to the user.

### 4.1 What a content.py looks like (the agent's whole job)

```python
from notes_kit import *

def build(story, kit, STYLES):
    kit.add_title_block(story, "Dynamic Programming",
                 "Core patterns, recognition, and complexity")
    kit.add_heading(story, "Dynamic Programming", level=1)
    kit.add_paragraph(story, "DP overlaps subproblems.")
    kit.add_heading(story, "Recognizing DP", level=2)
    kit.add_bullets(story, [
        "<b>Optimal substructure</b> — built from optimal sub-solutions",
        "<b>Overlapping subproblems</b> — same subproblem recurs",
    ])
    kit.add_code(story, "dp[i] = max(dp[i-1], dp[i-2]+arr[i])", language="python")
    kit.add_callout(story, "Define state + transition before coding.", kind="tip")
```

Notice: the agent only fills strings. It never names styles, counts pixels, or imports
reportlab. The skill does everything else.

### 4.2 Repair loop heuristics (turn validation feedback into edits)

| Issue kind             | How the agent fixes it in content.py                          |
|------------------------|---------------------------------------------------------------|
| `code_overflow`        | Break long lines (`\\` continuation) or shorten variable names in that `add_code` block. |
| `orphan_heading`       | Wrap the `add_heading` + following block in `kit.add_keep_together(story, lambda s: ..., lambda s: ...)`. |
| `text_touches_margin`  | Likely a too-wide table; pass `col_widths` summing to `PAGE_SIZE[0] - 2*MARGIN`. |
| `overflow`             | Reduce `add_paragraph` text length or insert `add_page_break` earlier. |
| `empty_page`           | Remove trailing `add_page_break`. |

---

## 5. Validation Heuristics (skill side)

Implemented in `runner.py validate`. Cheap checks; do not aim for perfection:

- **orphan_heading**: a page whose bottom-most flowable is an H1/H2/H3 Paragraph. Use
  `pdfplumber.extract_words()` + bottom Y threshold.
- **code_overflow**: any code-block Table whose right edge X exceeds
  `PAGE_SIZE[0] - MARGIN + 1pt`. Easier: check the longest line in each `add_code` call when
  building; record `(page, line_index, length)` if length × `fontSize * 0.6` > frame width.
- **text_touches_margin**: any word rect crossing X = `PAGE_SIZE[0]-MARGIN`.
- **empty_page**: page has less than ~30 chars of extracted text AND less than 2 images.
- All heuristics must include the offending `page` number for the agent to reason about.

---

## 6. Design Tokens (locked palette — do not let the agent change)

Copied verbatim from guide §2; expose only via `theme=` switch at the top level.

| Token        | Hex       | Used for                                |
|--------------|-----------|-----------------------------------------|
| INK          | #1A1A1A   | body text                               |
| HEADING      | #0F172A   | H1/H3, title                            |
| ACCENT       | #2563EB   | H2 accent, rules, bullets, footer right-number |
| ACCENT_2     | #FF8A3D   | callout titles only (sparingly)         |
| MUTED        | #64748B   | subtitles, page numbers, captions        |
| CODE_BG      | #0F172A   | code block background                   |
| CODE_TEXT    | #E2E8F0   | code text                               |
| TABLE_HEAD   | #1E293B   | table header row                        |
| ROW_ALT      | #F1F5F9   | zebra striping                          |
| BORDER       | #CBD5E1   | hairlines, dividers, footer rule         |
| CALLOUT_INFO | bg #EFF6FF / border #2563EB |
| CALLOUT_TIP  | bg #ECFDF5 / border #059669 |
| CALLOUT_WARN | bg #FFFBEB / border #D97706 |
| CALLOUT_IMPORTANT | bg #FEF2F2 / border #DC2626 |

`PAGE_SIZE = A4`, `MARGIN = 20*mm`, bottom margin bumped by `8*mm` to fit the footer.

---

## 7. Type Hierarchy (font sizes & whitespace)

From guide §3 — keep exactly. **The agent must not override these.**

| Style          | Font                | Size | Color   | Space before/after | Leading |
|----------------|---------------------|------|---------|--------------------|---------|
| NotesTitle     | Helvetica-Bold      | 26   | HEADING | 0 / 4              | 30      |
| NotesSubtitle  | Helvetica           | 12   | MUTED   | 0 / 18            | 16      |
| H1             | Helvetica-Bold      | 18   | HEADING | 18 / 8            | 22      |
| H2             | Helvetica-Bold      | 14   | ACCENT  | 14 / 6            | 18      |
| H3             | Helvetica-Bold      | 11.5 | HEADING | 10 / 4            | 15      |
| Body           | Helvetica           | 10.5 | INK     | 0 / 8             | 15      | just |
| BulletText     | Helvetica           | 10.5 | INK     | 0 / 3             | 14.5    |
| Code           | Courier             | 9    | CODE_TEXT | 0/0             | 13      |
| Caption        | Helvetica           | 8.5  | MUTED   | 2 / 0             | 11      | center |
| CalloutTitle   | Helvetica-Bold      | 10   | border  | 0 / 2             | 13      |
| CalloutBody    | Helvetica           | 9.5  | INK     | 0 / 0             | 13.5    |
| Quote          | Helvetica-Oblique   | 10.5 | MUTED   | 0 / 8             | 15      | leftIndent 14 |

---

## 8. Build Pipeline Internals (runner.py build)

Sequential steps inside the build command:

1. Sanity: assert `--content` ends in `.py` and exists; assert parent dir is writable.
2. Inject `PDF_Skill` repo dir into `sys.path` so `from notes_kit import *` resolves.
3. Dynamically import content module; confirm it has callable `build`. If not → emit error
   `"content.py must define build(story, kit, STYLES)"` and exit.
4. Construct story = []. Call `build(story, kit, STYLES)`.
5. Wrap assembly: `generate_notes_pdf(out_path, title, subtitle, lambda s: s.extend(story),
   theme)`. Equivalently: append title block, then `story`, then `doc.build`.
6. Catch `reportlab`-level exceptions; include the failing flowable's index when possible.
7. Page count via `pypdf.PdfReader(out_path).pages`.
8. If `--preview`: convert first 2 pages to PNGs at 120 DPI into the run folder.
9. Emit BuildResponse JSON on `stdout`. ALL other diagnostics go to `stderr` only.

---

## 9. Robustness / Self-Healing Rules

The skill must be forgiving so a weak model can succeed on the first try:

- Helpers must coerce inputs to strings gracefully (`add_paragraph` accepts non-str → `str(x)`).
- `add_code` always escapes `& < >` no matter what the agent passed.
- `add_table` casts every cell via `str(c)` before wrapping in `Paragraph`.
- Missing `language` arg → no language tag (don't crash).
- Unknown callout `kind` → fall back to `"info"` (log a warning, continue).
- Image path missing → insert a red-bordered "[missing image: path]" placeholder instead of
  raising.
- `add_keep_together` must accept any callable accepting a list.
- All helpers tolerate trailing whitespace / Unicode in text.

---

## 10. Dependency Budget

Pin in `pyproject.toml`:
- `reportlab` (>=4.0)
- `pdfplumber` (>=0.10)  — for overflow/margin inspection in `validate`.
- `pypdf` (>=4.0)        — page counting, lightweight.
- `pdf2image` (>=1.17)  — PNG previews. (requires system `poppler-utils`, documented in README.)
- `matplotlib` (>=3.8)  — optional, for the `render_latex_to_png` extension; lazy-imported so
  absent matplotlib doesn't break the basic build.
- `pydantic` (>=2.0)    — schemas.

Install hint committed in README:
`pip install reportlab pdfplumber pypdf pdf2image matplotlib pydantic --break-system-packages`

---

## 11. Deliverables Checklist (this repo)

- [ ] `plan.md`         — this file.
- [ ] `func.md`         — snippet library for the agent.
- [ ] `notes_kit.py`   — full kit (design tokens, styles, all `add_*`, NotesCanvas,
                         `generate_notes_pdf`).
- [ ] `runner.py`       — `build`, `validate`, `init` subcommands.
- [ ] `schemas/generate_spec.py` — Pydantic request/response models.
- [ ] `SKILL.md`        — frontmatter + usage.
- [ ] `pyproject.toml`  — dependency list pinned.
- [ ] `README.md`       — install + agent-usage examples.
- [ ] `workspace/.gitkeep` — keep empty sandbox tracked.

---

## 12. Future Extensions (don't build now, just remember)

- Auto-TOC via custom `afterFlowable` hook (guide §10).
- Pygments-based code highlighting (custom ReportLab XML formatter).
- `theme="dark"` variant — swap §6 palette; reuse all helpers unchanged.
- Two-column reference layout via `BaseDocTemplate` + `Frame`.
- Header banner with a configurable accent color per document.

---

## 13. Decision Log (use once code exists)

Track non-obvious choices here so future edits stay consistent:
- 2026-07-07: stick with Base14 by default; custom fonts are opt-in.
- 2026-07-07: helpers mutate story in place (no return) — simpler for weak LLMs.
- 2026-07-07: footer shows `"<title>"` left, `"Page X of Y"` right — single source: NotesCanvas.
- 2026-07-07: validate uses `pdfplumber` on the *rendered* PDF (post-hoc), not internal hooks.