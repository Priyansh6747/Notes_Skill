#!/usr/bin/env python3
"""runner.py — CLI entry point for the PDF notes skill.

Subcommands:
    init      Scaffold a workspace/run<N>/content.py template
    build     Compile content.py → notes.pdf (+ optional preview PNGs)
    validate  Scan a rendered PDF for layout issues (orphan headings, overflow, etc.)

Usage (from repo root):
    python3 runner.py init --name dp_notes
    python3 runner.py build --content workspace/run1/content.py --out workspace/run1/notes.pdf --title "DP" --preview
    python3 runner.py validate --pdf workspace/run1/notes.pdf
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

# Ensure the repo root is on sys.path so `from notes_kit import *` resolves
REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

CONTENT_TEMPLATE = '''\
from notes_kit import *

def build(story, kit, STYLES):
    """Agent-authored notes-as-code. Edit below this line."""
    # kit.add_title_block(story, "TOPIC TITLE", "one-line subtitle")
    # kit.add_heading(story, "Section 1", level=1)
    # kit.add_paragraph(story, "Body text goes here.")
    # kit.add_heading(story, "Sub-section", level=2)
    # kit.add_bullets(story, [
    #     "First key point",
    #     "Second key point with <b>bold</b> term",
    # ])
    # kit.add_code(story, "print('hello')", language="python")
    # kit.add_callout(story, "Define state + transition before coding.", kind="tip")
    # kit.add_table(story,
    #     headers=["Approach", "Time", "Space"],
    #     rows=[["Naive", "O(2<super>n</super>)", "O(n)"]])
    # kit.add_divider(story)
    pass
'''


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _next_run_id(workspace: Path) -> int:
    """Find the next available run ID by scanning workspace/run* dirs."""
    existing = []
    if workspace.exists():
        for entry in workspace.iterdir():
            if entry.is_dir() and entry.name.startswith("run"):
                try:
                    num = int(entry.name.removeprefix("run"))
                    existing.append(num)
                except ValueError:
                    pass
    return max(existing, default=0) + 1


def _emit(obj: dict):
    """Print JSON to stdout (the agent contract)."""
    print(json.dumps(obj, indent=2))


# ---------------------------------------------------------------------------
# init
# ---------------------------------------------------------------------------

def cmd_init(args: argparse.Namespace):
    workspace = REPO_ROOT / "workspace"
    workspace.mkdir(exist_ok=True)

    run_id = _next_run_id(workspace)
    run_dir = workspace / f"run{run_id}"
    run_dir.mkdir(parents=False, exist_ok=True)

    content_path = run_dir / "content.py"
    content_path.write_text(CONTENT_TEMPLATE)

    _emit({
        "success": True,
        "run_dir": str(run_dir.relative_to(REPO_ROOT)),
        "content_path": str(content_path.relative_to(REPO_ROOT)),
        "message": f"Scaffolded run{run_id}. Edit content.py, then run build.",
    })


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------

def cmd_build(args: argparse.Namespace):
    content_path = Path(args.content).resolve()
    out_path = Path(args.out).resolve()
    title = args.title or "Notes"
    subtitle = args.subtitle
    preview = args.preview
    theme = args.theme or "light"

    errors: list[str] = []
    warnings: list[str] = []
    previews: list[str] = []

    # 1. Sanity checks
    if not content_path.exists():
        errors.append(f"Content file not found: {content_path}")
        _emit({"success": False, "pdf_path": None, "pages": 0,
               "previews": [], "warnings": [], "errors": errors})
        return

    if not content_path.suffix == ".py":
        errors.append(f"Content file must be .py, got: {content_path.suffix}")
        _emit({"success": False, "pdf_path": None, "pages": 0,
               "previews": [], "warnings": [], "errors": errors})
        return

    out_path.parent.mkdir(parents=True, exist_ok=True)

    # 2. Dynamic import of content module
    try:
        spec = importlib.util.spec_from_file_location("content", str(content_path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:
        errors.append(f"ImportError in content.py: {type(e).__name__}: {e}")
        _emit({"success": False, "pdf_path": None, "pages": 0,
               "previews": [], "warnings": [], "errors": errors})
        return

    if not hasattr(mod, "build") or not callable(mod.build):
        errors.append("content.py must define build(story, kit, STYLES)")
        _emit({"success": False, "pdf_path": None, "pages": 0,
               "previews": [], "warnings": [], "errors": errors})
        return

    # 3. Run the build
    try:
        import notes_kit
        story: list = []
        mod.build(story, notes_kit, notes_kit.STYLES)

        def _content_builder(s: list):
            s.extend(story)

        notes_kit.generate_notes_pdf(
            str(out_path), title, subtitle, _content_builder, theme=theme,
        )
    except Exception as e:
        errors.append(f"BuildError: {type(e).__name__}: {e}")
        _emit({"success": False, "pdf_path": None, "pages": 0,
               "previews": [], "warnings": [], "errors": errors})
        return

    # 4. Page count
    page_count = 0
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(out_path))
        page_count = len(reader.pages)
    except Exception as e:
        warnings.append(f"Could not read page count: {e}")

    # 5. Preview PNGs
    if preview:
        try:
            from pdf2image import convert_from_path
            pages = convert_from_path(str(out_path), dpi=120)
            for i, page_img in enumerate(pages[:2]):
                preview_path = out_path.parent / f"preview_p{i + 1}.png"
                page_img.save(str(preview_path))
                previews.append(str(preview_path.relative_to(REPO_ROOT)))
        except Exception as e:
            warnings.append(f"Preview generation failed: {e}")

    _emit({
        "success": True,
        "pdf_path": str(out_path.relative_to(REPO_ROOT)),
        "pages": page_count,
        "previews": previews,
        "warnings": warnings,
        "errors": errors,
    })


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------

def cmd_validate(args: argparse.Namespace):
    pdf_path = Path(args.pdf).resolve()
    errors: list[str] = []
    issues: list[dict] = []

    if not pdf_path.exists():
        _emit({"success": False, "issues": [],
               "errors": [f"PDF not found: {pdf_path}"]})
        return

    try:
        import pdfplumber
    except ImportError:
        _emit({"success": False, "issues": [],
               "errors": ["pdfplumber is required for validation. Install with: uv add pdfplumber"]})
        return

    try:
        from pypdf import PdfReader
        reader = PdfReader(str(pdf_path))
        page_count = len(reader.pages)
    except Exception as e:
        _emit({"success": False, "issues": [],
               "errors": [f"Cannot read PDF: {e}"]})
        return

    from notes_kit import PAGE_SIZE, MARGIN
    frame_right = PAGE_SIZE[0] - MARGIN + 1  # 1pt tolerance
    frame_left = MARGIN - 1

    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            for page_idx, page in enumerate(pdf.pages):
                page_num = page_idx + 1

                # --- orphan_heading ---
                # Heuristic: page whose last text block is very short (heading-like)
                # and sits near the bottom of the page.
                words = page.extract_words() if hasattr(page, "extract_words") else []
                if words:
                    # Find the Y position of the last "line" of text
                    bottom_words = [w for w in words if w.get("bottom", 0) > page.height * 0.85]
                    if bottom_words:
                        # Check if those bottom words form a short line (likely a heading)
                        bottom_text = " ".join(w.get("text", "") for w in bottom_words)
                        if len(bottom_text) < 80 and not bottom_text.endswith((".", ",", ";", ":")):
                            issues.append({
                                "kind": "orphan_heading",
                                "page": page_num,
                                "severity": "warn",
                                "detail": (
                                    f"Short text at page bottom ({len(bottom_text)} chars). "
                                    "Consider wrapping with add_keep_together."
                                ),
                            })

                # --- text_touches_margin ---
                for word in words:
                    x0 = word.get("x0", 0)
                    x1 = word.get("x1", 0)
                    if x1 > frame_right:
                        issues.append({
                            "kind": "text_touches_margin",
                            "page": page_num,
                            "severity": "error",
                            "detail": f"Word '{word.get('text', '')}' extends past right margin (x1={x1:.0f}).",
                        })
                    if x0 < frame_left:
                        issues.append({
                            "kind": "text_touches_margin",
                            "page": page_num,
                            "severity": "error",
                            "detail": f"Word '{word.get('text', '')}' extends past left margin (x0={x0:.0f}).",
                        })

                # --- code_overflow ---
                # Tables with dark backgrounds that extend beyond the frame
                for table in (page.find_tables() if hasattr(page, "find_tables") else []):
                    bbox = table.bbox  # (x0, y0, x1, y1)
                    if bbox[2] > frame_right:
                        issues.append({
                            "kind": "code_overflow",
                            "page": page_num,
                            "severity": "error",
                            "detail": f"Table/code block extends past right margin (x1={bbox[2]:.0f}).",
                        })

                # --- empty_page ---
                text = page.extract_text() or ""
                images = page.images if hasattr(page, "images") else []
                if len(text.strip()) < 30 and len(images) < 2:
                    issues.append({
                        "kind": "empty_page",
                        "page": page_num,
                        "severity": "warn",
                        "detail": "Page has very little content (possible empty trailing page).",
                    })

    except Exception as e:
        errors.append(f"Validation error: {type(e).__name__}: {e}")

    _emit({
        "success": True,
        "issues": issues,
        "errors": errors,
    })


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        prog="runner",
        description="PDF notes skill runner — build, validate, and scaffold notes-as-code.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Scaffold a workspace/run<N>/content.py")
    p_init.add_argument("--name", type=str, default=None, help="Optional run name hint")

    # build
    p_build = sub.add_parser("build", help="Build notes.pdf from content.py")
    p_build.add_argument("--content", required=True, help="Path to content.py")
    p_build.add_argument("--out", required=True, help="Output PDF path")
    p_build.add_argument("--title", type=str, default="Notes", help="Document title")
    p_build.add_argument("--subtitle", type=str, default=None, help="Document subtitle")
    p_build.add_argument("--preview", action="store_true", help="Render first 2 pages to PNG")
    p_build.add_argument("--theme", type=str, default="light", help="Theme: light | dark")

    # validate
    p_val = sub.add_parser("validate", help="Validate a rendered PDF for layout issues")
    p_val.add_argument("--pdf", required=True, help="Path to the PDF to validate")

    args = parser.parse_args()

    if args.command == "init":
        cmd_init(args)
    elif args.command == "build":
        cmd_build(args)
    elif args.command == "validate":
        cmd_validate(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
