from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem
from reportlab.lib.enums import TA_LEFT


REPO_ROOT = Path(__file__).resolve().parents[2]
IN_MD = REPO_ROOT / "data" / "benchmarks" / "report.md"
OUT_PDF = REPO_ROOT / "data" / "benchmarks" / "report.pdf"


def _read_md(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _escape_for_reportlab(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return text


def _md_inline_to_rich(text: str) -> str:
    """
    Very small markdown inline handling:
    - **bold** -> <b>bold</b>
    - `code` -> <font name="Courier">code</font>
    """
    t = _escape_for_reportlab(text)

    # bold
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)

    # inline code
    t = re.sub(r"`(.+?)`", r'<font name="Courier">\1</font>', t)
    return t


@dataclass
class Block:
    kind: str  # "h1" | "h2" | "p" | "ul"
    text: str
    items: List[str] | None = None


def _parse_md(md: str) -> List[Block]:
    """
    Minimal markdown parser for OUR report.md shape:
    - # H1
    - ## H2
    - paragraphs
    - unordered lists with '- '
    """
    lines = [ln.rstrip() for ln in md.splitlines()]
    blocks: List[Block] = []

    i = 0
    while i < len(lines):
        ln = lines[i].strip()

        if not ln:
            i += 1
            continue

        if ln.startswith("# "):
            blocks.append(Block(kind="h1", text=ln[2:].strip(), items=None))
            i += 1
            continue

        if ln.startswith("## "):
            blocks.append(Block(kind="h2", text=ln[3:].strip(), items=None))
            i += 1
            continue

        # unordered list
        if ln.startswith("- "):
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(lines[i].strip()[2:].strip())
                i += 1
            blocks.append(Block(kind="ul", text="", items=items))
            continue

        # paragraph (consume until blank or header/list)
        para_lines = [ln]
        i += 1
        while i < len(lines):
            peek = lines[i].strip()
            if (not peek) or peek.startswith("# ") or peek.startswith("## ") or peek.startswith("- "):
                break
            para_lines.append(peek)
            i += 1

        blocks.append(Block(kind="p", text=" ".join(para_lines), items=None))

    return blocks


def build_pdf(md_text: str, out_path: Path) -> None:
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        alignment=TA_LEFT,
        spaceAfter=12,
    )

    h2_style = ParagraphStyle(
        "H2Style",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        spaceBefore=10,
        spaceAfter=6,
        alignment=TA_LEFT,
    )

    p_style = ParagraphStyle(
        "PStyle",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=14,
        spaceAfter=6,
        alignment=TA_LEFT,
    )

    bullet_style = ParagraphStyle(
        "BulletStyle",
        parent=p_style,
        leftIndent=14,
        spaceAfter=2,
    )

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        leftMargin=0.85 * inch,
        rightMargin=0.85 * inch,
        topMargin=0.85 * inch,
        bottomMargin=0.85 * inch,
        title="Resume Benchmark Report",
        author="ResumeBenchmark",
    )

    story = []
    blocks = _parse_md(md_text)

    for b in blocks:
        if b.kind == "h1":
            story.append(Paragraph(_md_inline_to_rich(b.text), title_style))
            story.append(Spacer(1, 6))

        elif b.kind == "h2":
            story.append(Paragraph(_md_inline_to_rich(b.text), h2_style))

        elif b.kind == "p":
            story.append(Paragraph(_md_inline_to_rich(b.text), p_style))

        elif b.kind == "ul" and b.items:
            # Build a bullet list
            items = []
            for it in b.items:
                items.append(ListItem(Paragraph(_md_inline_to_rich(it), bullet_style)))
            story.append(ListFlowable(items, bulletType="bullet", leftIndent=18))
            story.append(Spacer(1, 6))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.build(story)


def main() -> None:
    if not IN_MD.exists():
        raise FileNotFoundError(f"Missing report.md at: {IN_MD}")

    md = _read_md(IN_MD)
    build_pdf(md, OUT_PDF)

    print(f"[OK] Wrote report PDF: {OUT_PDF}")


if __name__ == "__main__":
    main()
