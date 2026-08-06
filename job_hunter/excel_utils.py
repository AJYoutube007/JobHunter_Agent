"""Excel export utilities without pandas."""

from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .models import JobAnalysis

COLUMNS = [
    "Date",
    "Job Title",
    "Company",
    "Location",
    "Remote",
    "Salary",
    "Skills",
    "Experience",
    "Match Score",
    "Apply URL",
    "Summary",
    "Status",
    "Notes",
]


def _dedupe_jobs(rows: list[dict]) -> list[dict]:
    """Remove duplicate jobs based on Apply URL."""

    seen = set()
    result = []

    for row in rows:
        url = (row.get("Apply URL") or "").strip()

        # Keep rows without URLs
        if not url:
            result.append(row)
            continue

        if url not in seen:
            seen.add(url)
            result.append(row)

    return result


def export_jobs(jobs: list[JobAnalysis], path: Path) -> tuple[Path, int]:
    rows = []

    for job in jobs:
        rows.append(
            {
                "Date": date.today().isoformat(),
                "Job Title": job.job_title,
                "Company": job.company,
                "Location": job.location,
                "Remote": job.remote_status,
                "Salary": job.salary,
                "Skills": ", ".join(job.required_skills),
                "Experience": job.experience,
                "Match Score": job.match_score,
                "Apply URL": job.apply_url,
                "Summary": job.summary,
                "Status": job.status,
                "Notes": job.notes or job.match_explanation,
            }
        )

    rows = _dedupe_jobs(rows)

    path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "Jobs"

    # Header
    ws.append(COLUMNS)

    # Style header
    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(bold=True, color="FFFFFF")

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    # Data
    for row in rows:
        ws.append([row.get(col, "") for col in COLUMNS])

    # Freeze header
    ws.freeze_panes = "A2"

    # Auto filter
    ws.auto_filter.ref = ws.dimensions

    # Auto width
    for column_cells in ws.columns:
        length = max(len(str(cell.value or "")) for cell in column_cells)
        width = min(max(length + 2, 14), 45)
        ws.column_dimensions[get_column_letter(column_cells[0].column)].width = width

    wb.save(path)

    return path, len(rows)