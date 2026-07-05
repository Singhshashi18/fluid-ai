"""Word document generation tool."""

import re
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from app.config import settings
from app.models.schemas import ExecutionPlan


class DocumentGenerator:
    def __init__(self, output_dir: Path | None = None):
        self.output_dir = output_dir or settings.output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        plan: ExecutionPlan,
        sections: list[dict],
        task_results: list[str],
    ) -> tuple[str, Path]:
        doc = Document()

        style = doc.styles["Normal"]
        style.font.name = "Calibri"
        style.font.size = Pt(11)

        title = doc.add_heading(plan.title, level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        meta = doc.add_paragraph()
        meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = meta.add_run(
            f"Document Type: {plan.document_type.replace('_', ' ').title()} | "
            f"Generated: {datetime.now().strftime('%B %d, %Y at %H:%M')}"
        )
        run.italic = True
        run.font.size = Pt(10)

        doc.add_paragraph()

        if plan.assumptions:
            doc.add_heading("Assumptions", level=1)
            for assumption in plan.assumptions:
                doc.add_paragraph(assumption, style="List Bullet")

        if sections:
            for section in sections:
                heading = section.get("heading", "Section")
                content = section.get("content", "")
                doc.add_heading(heading, level=1)
                self._add_content(doc, content)
        else:
            doc.add_heading("Document Content", level=1)
            for i, result in enumerate(task_results, 1):
                doc.add_heading(f"Step {i}", level=2)
                self._add_content(doc, result)

        doc.add_heading("Execution Summary", level=1)
        summary_table = doc.add_table(rows=1, cols=3)
        summary_table.style = "Table Grid"
        headers = summary_table.rows[0].cells
        headers[0].text = "Step"
        headers[1].text = "Task"
        headers[2].text = "Status"

        for task in plan.tasks:
            row = summary_table.add_row().cells
            row[0].text = str(task.id)
            row[1].text = task.title
            row[2].text = task.status.value

        filename = self._safe_filename(plan.title) + ".docx"
        filepath = self.output_dir / filename
        doc.save(str(filepath))
        return filename, filepath

    def _add_content(self, doc: Document, content: str | list) -> None:
        if isinstance(content, list):
            text = "\n".join(str(item) for item in content)
        else:
            text = str(content)

        for line in text.split("\n"):
            stripped = line.strip()
            if not stripped:
                continue
            if re.match(r"^[\d]+[\.\)]\s", stripped) or stripped.startswith("- ") or stripped.startswith("* "):
                bullet_text = re.sub(r"^[\d]+[\.\)]\s|^[-*]\s", "", stripped)
                doc.add_paragraph(bullet_text, style="List Bullet")
            else:
                doc.add_paragraph(stripped)

    def _safe_filename(self, title: str) -> str:
        safe = re.sub(r"[^\w\s-]", "", title).strip().replace(" ", "_")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{safe[:50]}_{timestamp}"
