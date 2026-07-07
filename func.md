# func.md — Snippet Library for the Agent

> Copy snippets from this file **verbatim**; only edit the *string arguments* and the `level=`
> / `kind=` / `language=` flags. Do not invent new helpers. Do not import reportlab. Do not
> touch styles directly.
>
> Each snippet has three parts: **Usage**, **Args**, **Snippet**. The kit is `notes_kit`,
> imported via `from notes_kit import *`. In `content.py` the agent calls them as
> `kit.add_*(...)` where `kit` is passed by the runner.

---

## 0. Mandatory header of every content.py

Every `content.py` MUST start like this. Nothing else at top.

```python
from notes_kit import *

def build(story, kit, STYLES):
    # ---- agent writes its notes-as-code below this line ----
    pass
```

`STYLES` is exposed for advanced use only — don't reach for it; prefer the `add_*` helpers.

---

## 1. Title block

`add_title_block(story, title, subtitle=None)`

```python
kit.add_title_block(story, "Dynamic Programming",
                    "Core patterns, recognition, and complexity")
```
- `title`    str. Shown as large bold title.
- `subtitle` optional str. Muted line under the title. Pass `None` to skip.

---

## 2. Headings (H1 / H2 / H3)

`add_heading(story, text, level=1)`

```python
kit.add_heading(story, "Dynamic Programming", level=1)
kit.add_heading(story, "Recognizing DP Problems", level=2)
kit.add_heading(story, "Bottom-Up Tabulation", level=3)
```
- `level` 1 (large), 2 (blue accent), 3 (smaller). Default `1`.
- H1 gets a thin rule under it automatically.

---

## 3. Body paragraph (supports inline tags)

`add_paragraph(story, text)`

```python
kit.add_paragraph(story,
    "DP solves problems by combining solutions to overlapping subproblems, "
    "storing results to avoid recomputation.<br/><br/>"
    "Time complexity: O(n<super>2</super>) naive, O(n log n) with a Fenwick tree.")
```
- Allowed inline tags: `<b> <i> <u> <sub> <super> <font color="#hex"> <br/>`.
- Use `<br/>` for line breaks; sequences of "<br/><br/>" make a blank line.

---

## 4. Bullet list

`add_bullets(story, items, bullet_char="•")`

```python
kit.add_bullets(story, [
    "<b>Optimal substructure</b> — optimal solution built from optimal sub-solutions",
    "<b>Overlapping subproblems</b> — the same subproblem recurs many times",
])
```
- Each item is a paragraph string (inline tags OK).
- Override bullet char with `bullet_char="*"` etc. Default `•`.

---

## 5. Numbered list

`add_numbered_list(story, items)`

```python
kit.add_numbered_list(story, [
    "Define the <b>state</b>: dp[i] = min cost to reach step i.",
    "Write the <b>transition</b>: dp[i] = min(dp[i-1], dp[i-2]) + cost[i].",
    "Pick a base case: dp[0] = 0.",
])
```

---

## 6. Code block (dark surface, monospace)

`add_code(story, code, language=None)`

```python
kit.add_code(story, """def fib(n, memo={}):
    if n <= 1:
        return n
    if n not in memo:
        memo[n] = fib(n - 1, memo) + fib(n - 2, memo)
    return memo[n]""", language="python")
```
- Pass raw code as a triple-quoted string. The kit **auto-escapes** `& < >`.
- `language` optional. If given, prints a small uppercase label above the block.
- **Watch line length** — keep lines under ~80 chars to avoid `_code_overflow` validation
  errors. Long expressions → split with backslash continuation or temporary variable.

---

## 7. Callout box

`add_callout(story, text, kind="info", title=None)`

Four kinds: `info`, `tip`, `warning`, `important`. Kit fills in default title if `title=None`.

```python
kit.add_callout(story,
    "Always define your <b>state</b> and <b>transition</b> before coding.",
    kind="tip")

kit.add_callout(story,
    "Watch for integer overflow when N > 10<super>9</super>.",
    kind="warning", title="Edge case")

kit.add_callout(story,
    "Never mutate the input array while iterating it.",
    kind="important")
```

---

## 8. Table (header + zebra rows)

`add_table(story, headers, rows, col_widths=None)`

```python
kit.add_table(story,
    headers=["Approach", "Time", "Space"],
    rows=[
        ["Naive recursion", "O(2<super>n</super>)", "O(n)"],
        ["Memoization",     "O(n)",            "O(n)"],
        ["Tabulation",      "O(n)",            "O(n) or O(1)"],
    ])
```
- `col_widths` optional list of `pts`. If omitted, columns share width equally.
- Sums of widths MUST equal `PAGE_SIZE[0] - 2*MARGIN` (~170*mm on A4) to avoid overflow:
```python
kit.add_table(story, headers=["A", "B"], rows=[["1","2"]],
              col_widths=[60*mm, 110*mm])
```

---

## 9. Divider

`add_divider(story)`

```python
kit.add_divider(story)
```
- Thin horizontal hairline; use to separate major sections.

---

## 10. Spacer

`add_space(story, height=8)`

```python
kit.add_space(story, height=12)
```
- `height` in points. Default 8.

---

## 11. Page break

`add_page_break(story)`

```python
kit.add_page_break(story)
```
- Force next block onto a new page. Avoid putting one at the very end (creates an empty page).

---

## 12. Blockquote

`add_quote(story, text, attribution=None)`

```python
kit.add_quote(story,
    "Premature optimization is the root of all evil.",
    attribution="Donald Knuth")
```

---

## 13. Image + caption

`add_image(story, path, width=None, caption=None)`

```python
kit.add_image(story, "workspace/run1/diagram.png",
              width=120*mm, caption="Recursion tree for fib(5).")
```
- `width` optional, in points or `mm`. Aspect ratio preserved.
- `caption` optional muted text below.
- If the file is missing the kit emits a red "[missing image]" placeholder instead of crashing.

---

## 14. Keep block together (anti-orphan)

`add_keep_together(story, *builders)`

Each builder is a lambda that takes a list `s` and calls `add_*` on it.

```python
kit.add_keep_together(story,
    lambda s: kit.add_heading(s, "Binary Search", level=2),
    lambda s: kit.add_paragraph(s, "Runs in O(log n)."),
    lambda s: kit.add_code(s, "lo, hi = 0, n\nwhile lo < hi:\n    mid = (lo+hi)//2",
                           language="python"))
```
- Use whenever you suspect a heading + first block could get split across a page.
- Also great for code blocks that shouldn't detach from their preceding label/caption.

---

## 15. Render LaTeX to PNG (math extension)

`render_latex_to_png(expr, path, fontsize=16)` (in kit)

```python
kit.render_latex_to_png(r"\sum_{i=1}^{n} i = \frac{n(n+1)}{2}",
                        "workspace/run1/sum.png")
kit.add_image(story, "workspace/run1/sum.png", width=140)
```
- Requires `matplotlib`. Skill lazy-imports; absent matplotlib → graceful error in JSON.
- Use only for heavy math (integrals, matrices). For sub/super only — use `<sub>`/`<super>`.

---

## 16. Full content.py template (copy this and edit)

```python
from notes_kit import *

def build(story, kit, STYLES):
    kit.add_title_block(story, "TOPIC TITLE", "one-line subtitle")

    kit.add_heading(story, "Section 1", level=1)
    kit.add_paragraph(story, "Intro paragraph for the section.")

    kit.add_heading(story, "Sub-section 1.1", level=2)
    kit.add_bullets(story, [
        "First key point",
        "Second key point with <b>bold</b> term",
    ])

    kit.add_heading(story, "Worked example", level=2)
    kit.add_code(story, "print('hello')", language="python")

    kit.add_callout(story, "Define state + transition before coding.", kind="tip")

    kit.add_heading(story, "Complexity", level=3)
    kit.add_table(story,
        headers=["Approach", "Time", "Space"],
        rows=[
            ["Naive", "O(2<super>n</super>)", "O(n)"],
            ["Memo",  "O(n)", "O(n)"],
        ])

    kit.add_divider(story)
    kit.add_paragraph(story, "End of notes.")
```

---

## 17. CLI invocation cheatsheet

Always run from the repo root with the same CWD.

```bash
# Scaffold a fresh run folder with content.py template
python3 runner.py init --name dp_notes
# → creates workspace/run1/content.py

# Build PDF + first-2-page PNG previews
python3 runner.py build --content workspace/run1/content.py \
                       --out    workspace/run1/notes.pdf \
                       --title  "Dynamic Programming" \
                       --subtitle "Patterns and complexity" \
                       --preview
# → prints BuildResponse JSON on stdout

# Validate rendered PDF (returns issues[])
python3 runner.py validate --pdf workspace/run1/notes.pdf
# → prints ValidateResponse JSON on stdout
```

---

## 18. Common-repair recipe (what to edit for each diagnostic)

| Diagnostic from JSON       | Action in content.py                                       |
|----------------------------|------------------------------------------------------------|
| `code_overflow`            | Shorten lines in the named `add_code` block.              |
| `orphan_heading`           | Wrap that heading + next block in `add_keep_together`.    |
| `text_touches_margin`      | Pass `col_widths` on the offending `add_table`.           |
| `overflow`                 | Shrink the longest paragraph or insert `add_page_break`.  |
| `empty_page`               | Delete the trailing `add_page_break`.                     |
| ImportError: 'add_…'       | Add missing `kit.` prefix.                                |
| NameError: STYLES          | Add `from notes_kit import *` at top (snippet §0).        |

---

## 19. Inline-tag quick math cheats

```python
"<b>bold</b>"
"<i>italic</i>"
"<u>underline</u>"
"x<super>2</super>"
"H<sub>2</sub>O"
"red <font color=\"#DC2626\">alert</font> word"
"line1<br/>line2"
```
Never paste raw Unicode super/subscripts (², ₀); they render as black boxes.

---

## 20. Anti-patterns (DO NOT do these)

- ❌ Importing `reportlab` in `content.py`.
- ❌ Referencing `STYLES["H1"]` directly to make a heading — use `kit.add_heading`.
- ❌ Defining your own `ParagraphStyle` to "custom" a paragraph — use a justified `add_paragraph`.
- ❌ Putting numeric strings like `O(2^n)` with the caret inside `add_code` *only* — for body
  text it must be `O(2<super>n</super>)`.
- ❌ Calling `story.append(...)` directly — always go through an `add_*` helper.
- ❌ Inserting `add_page_break` as the very last call.
- ❌ Hand-rolling bullet characters (`"- item"`) instead of using `add_bullets`.
- ❌ Splitting long code lines with literal `\\` inside string — Python auto-concat is fine,
  but trim line length to <~80 chars.

---

## End of func.md