"""Excel template generation, validation, preview, and transactional bulk import."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from io import BytesIO
from typing import Literal
import uuid

from fastapi import HTTPException, status
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.rbac import AdminRole
from app.core.time_ist import compute_competition_context, ensure_utc
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.submission import Submission
from app.schemas.admin_management import (
    AdminExcelExistingChallengeInfo,
    AdminExcelImportCommitResult,
    AdminExcelImportPreviewData,
    AdminExcelPreviewRow,
    parse_and_validate_leetcode_problem_url,
)
from app.services.competition_service import load_competition_settings_or_404

MAX_EXCEL_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_EXCEL_DATA_ROWS = 2000

REQUIRED_COLUMNS = (
    "Problem Title",
    "LeetCode Problem URL",
    "Difficulty",
)
OPTIONAL_COLUMNS = (
    "Topic / Pattern",
    "Student-Visible Summary",
    "Internal Club Notes",
)
ALL_CANONICAL_COLUMNS = REQUIRED_COLUMNS + OPTIONAL_COLUMNS
VALID_DIFFICULTIES = frozenset({"Easy", "Medium", "Hard"})

TEMPLATE_EXAMPLES = (
    (
        "Two Sum",
        "https://leetcode.com/problems/two-sum/",
        "Easy",
        "Hash Table",
        "Find two numbers that add up to target",
        "Example row 1 (replace or clear before upload) — Introductory problem",
    ),
    (
        "Add Two Numbers",
        "https://leetcode.com/problems/add-two-numbers/",
        "Medium",
        "Linked List",
        "Add two numbers represented by linked lists",
        "Example row 2 (replace or clear before upload) — Focus on carry handling",
    ),
    (
        "Median of Two Sorted Arrays",
        "https://leetcode.com/problems/median-of-two-sorted-arrays/",
        "Hard",
        "Binary Search",
        "Find the median of two sorted arrays",
        "Example row 3 (replace or clear before upload) — Advanced problem",
    ),
)


@dataclass
class _ParsedRow:
    excel_row: int
    sequence_index: int
    competition_day: int | None
    competition_date: date | None
    title: str
    raw_url: str
    canonical_url: str | None
    slug: str | None
    difficulty: str
    topic: str
    summary: str
    internal_notes: str
    errors: list[str]
    warnings: list[str]
    is_valid: bool
    import_status: str
    existing_challenge: AdminExcelExistingChallengeInfo | None = None


def _role_label(role: str) -> str:
    return "Super Admin" if role == AdminRole.SUPER_ADMIN.value else "Club Admin"


def build_problems_excel_template() -> bytes:
    """Build the formatted Decade Dash .xlsx upload template with Problems & Instructions sheets."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Problems"

    header_fill = PatternFill(start_color="5741C8", end_color="5741C8", fill_type="solid")
    example_fill = PatternFill(start_color="F6F7FC", end_color="F6F7FC", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=11, color="252640")
    thin_side = Side(style="thin", color="D6D8EA")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    ws.append(list(ALL_CANONICAL_COLUMNS))
    for col_idx in range(1, len(ALL_CANONICAL_COLUMNS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        cell.border = cell_border
    ws.row_dimensions[1].height = 26
    ws.freeze_panes = "A2"

    for row_idx, row_values in enumerate(TEMPLATE_EXAMPLES, start=2):
        ws.append(list(row_values))
        for col_idx in range(1, len(ALL_CANONICAL_COLUMNS) + 1):
            c = ws.cell(row=row_idx, column=col_idx)
            c.fill = example_fill
            c.font = body_font
            c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            c.border = cell_border
        ws.row_dimensions[row_idx].height = 22

    widths = [30, 52, 16, 24, 46, 44]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width

    diff_validation = DataValidation(
        type="list",
        formula1='"Easy,Medium,Hard"',
        allow_blank=False,
        showErrorMessage=True,
        errorTitle="Invalid Difficulty",
        error="Difficulty must be Easy, Medium, or Hard.",
    )
    ws.add_data_validation(diff_validation)
    diff_validation.add("C2:C500")

    # Sheet 2: Instructions
    inst = wb.create_sheet(title="Instructions")
    inst_rows = [
        ("Decade Dash — Excel Bulk Problem Upload Instructions", ""),
        ("Overview", "Each non-empty row on the 'Problems' sheet corresponds to one sequential competition day starting with Day 1."),
        ("Ordering & Assignment", "Problems are assigned strictly in row order (Row 1 -> Day 1, Row 2 -> Day 2, ...)."),
        ("Blank Rows", "Completely blank rows are automatically ignored and do not consume a competition day."),
        ("Duration Limit", "Only the first N valid problem records are imported, where N = (End Date - Start Date) + 1. Extra rows are skipped without extending the competition."),
        ("Illustrative Examples", "Rows 2-4 on the 'Problems' sheet are illustrative examples ONLY. Replace or clear them before uploading; they are never automatically saved to the database."),
        ("Existing Challenges & Safety", "Existing challenges with student submissions or already-opened dates are protected and cannot be overwritten through bulk upload."),
        ("", ""),
        ("Column Reference", "Requirement & Accepted Values"),
        ("A — Problem Title", "Required. Problem name (2-200 characters)."),
        ("B — LeetCode Problem URL", "Required. Full HTTPS URL pointing to leetcode.com/problems/<slug>/ (no spaces or duplicate URLs)."),
        ("C — Difficulty", "Required. Must be exactly one of: Easy, Medium, Hard."),
        ("D — Topic / Pattern", "Optional. Primary algorithm/data structure topic (defaults to General if left blank)."),
        ("E — Student-Visible Summary", "Optional. Shown to students on the problem's competition day once unlocked."),
        ("F — Internal Club Notes", "Optional. Admin-only internal notes (never exposed to students)."),
    ]
    for r_idx, (col_a, col_b) in enumerate(inst_rows, start=1):
        inst.cell(row=r_idx, column=1, value=col_a)
        inst.cell(row=r_idx, column=2, value=col_b)
        c1 = inst.cell(row=r_idx, column=1)
        c2 = inst.cell(row=r_idx, column=2)
        c1.alignment = Alignment(vertical="top", wrap_text=True)
        c2.alignment = Alignment(vertical="top", wrap_text=True)
        if r_idx in (1, 9):
            c1.fill = header_fill
            c2.fill = header_fill
            c1.font = header_font
            c2.font = header_font
        else:
            c1.font = Font(name="Calibri", size=11, bold=bool(col_a), color="252640")
            c2.font = body_font
    inst.column_dimensions["A"].width = 32
    inst.column_dimensions["B"].width = 88

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _cell_str(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _inspect_workbook(
    db: Session,
    *,
    filename: str,
    file_bytes: bytes,
    now_utc: datetime,
) -> tuple[AdminExcelImportPreviewData, list[_ParsedRow]]:
    cleaned_name = (filename or "upload.xlsx").strip()
    if not cleaned_name.lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Only .xlsx Excel workbooks are accepted.",
        )
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded Excel file is empty.",
        )
    if len(file_bytes) > MAX_EXCEL_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded Excel file exceeds the 5 MB limit.",
        )

    try:
        wb = load_workbook(BytesIO(file_bytes), data_only=True)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed or corrupted Excel (.xlsx) workbook.",
        ) from exc

    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    ws = wb["Problems"] if "Problems" in wb.sheetnames else wb.active
    workbook_errors: list[str] = []
    warnings: list[str] = []

    if ws is None or ws.max_row < 1:
        workbook_errors.append("Excel workbook contains no header row or data.")
        return (
            AdminExcelImportPreviewData(
                filename=cleaned_name,
                competition_start_date=comp_settings.start_date,
                competition_end_date=comp_settings.end_date,
                total_competition_days=ctx.total_days,
                total_non_empty_rows=0,
                blank_rows_ignored=0,
                valid_problems_detected=0,
                invalid_rows_count=0,
                invalid_in_window_count=0,
                problems_to_schedule=0,
                conflicts_count=0,
                replaceable_conflicts_count=0,
                protected_conflicts_count=0,
                remaining_empty_slots=ctx.total_days,
                extra_problems_skipped=0,
                workbook_errors=workbook_errors,
                warnings=warnings,
                can_commit_cleanly=False,
                requires_conflict_decision=False,
                rows=[],
            ),
            [],
        )

    # Validate headers in Row 1
    header_map: dict[str, int] = {}
    unexpected_headers: list[str] = []
    for col_idx in range(1, ws.max_column + 1):
        hdr = _cell_str(ws.cell(row=1, column=col_idx).value)
        if not hdr:
            continue
        if hdr not in ALL_CANONICAL_COLUMNS:
            unexpected_headers.append(hdr)
        elif hdr in header_map:
            unexpected_headers.append(f"Duplicate column '{hdr}'")
        else:
            header_map[hdr] = col_idx

    missing_required = [col for col in REQUIRED_COLUMNS if col not in header_map]
    if missing_required:
        workbook_errors.append(
            f"Missing required column(s): {', '.join(missing_required)}."
        )
    if unexpected_headers:
        workbook_errors.append(
            f"Unexpected column header(s): {', '.join(unexpected_headers)}. "
            f"Expected columns: {', '.join(ALL_CANONICAL_COLUMNS)}."
        )

    if workbook_errors:
        wb.close()
        return (
            AdminExcelImportPreviewData(
                filename=cleaned_name,
                competition_start_date=comp_settings.start_date,
                competition_end_date=comp_settings.end_date,
                total_competition_days=ctx.total_days,
                total_non_empty_rows=0,
                blank_rows_ignored=0,
                valid_problems_detected=0,
                invalid_rows_count=0,
                invalid_in_window_count=0,
                problems_to_schedule=0,
                conflicts_count=0,
                replaceable_conflicts_count=0,
                protected_conflicts_count=0,
                remaining_empty_slots=ctx.total_days,
                extra_problems_skipped=0,
                workbook_errors=workbook_errors,
                warnings=warnings,
                can_commit_cleanly=False,
                requires_conflict_decision=False,
                rows=[],
            ),
            [],
        )

    if ws.max_row - 1 > MAX_EXCEL_DATA_ROWS:
        wb.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Workbook exceeds maximum supported data rows ({MAX_EXCEL_DATA_ROWS}).",
        )

    existing_challenges = list(db.scalars(select(Challenge)).all())
    sub_counts_rows = db.execute(
        select(Submission.challenge_id, func.count(Submission.id)).group_by(Submission.challenge_id)
    ).all()
    sub_count_by_challenge: dict[str, int] = {
        str(cid): int(cnt or 0) for cid, cnt in sub_counts_rows
    }
    existing_by_day: dict[int, Challenge] = {ch.day_number: ch for ch in existing_challenges}
    existing_by_slug: dict[str, Challenge] = {ch.slug.lower(): ch for ch in existing_challenges}

    parsed_rows: list[_ParsedRow] = []
    seen_urls: dict[str, int] = {}
    blank_rows_ignored = 0
    seq = 0

    for excel_row in range(2, ws.max_row + 1):
        title = _cell_str(ws.cell(row=excel_row, column=header_map["Problem Title"]).value)
        raw_url = _cell_str(ws.cell(row=excel_row, column=header_map["LeetCode Problem URL"]).value)
        raw_diff = _cell_str(ws.cell(row=excel_row, column=header_map["Difficulty"]).value)
        topic = (
            _cell_str(ws.cell(row=excel_row, column=header_map["Topic / Pattern"]).value)
            if "Topic / Pattern" in header_map
            else ""
        )
        summary = (
            _cell_str(ws.cell(row=excel_row, column=header_map["Student-Visible Summary"]).value)
            if "Student-Visible Summary" in header_map
            else ""
        )
        notes = (
            _cell_str(ws.cell(row=excel_row, column=header_map["Internal Club Notes"]).value)
            if "Internal Club Notes" in header_map
            else ""
        )

        if not any((title, raw_url, raw_diff, topic, summary, notes)):
            blank_rows_ignored += 1
            continue

        seq += 1
        row_errors: list[str] = []
        row_warnings: list[str] = []

        if not title:
            row_errors.append(f"Row {excel_row}: Problem Title is missing.")
        elif len(title) < 2 or len(title) > 200:
            row_errors.append(f"Row {excel_row}: Problem Title must be 2–200 characters.")

        canonical_url: str | None = None
        slug: str | None = None
        if not raw_url:
            row_errors.append(f"Row {excel_row}: LeetCode Problem URL is missing.")
        else:
            try:
                canonical_url, slug = parse_and_validate_leetcode_problem_url(raw_url)
            except ValueError as exc:
                row_errors.append(f"Row {excel_row}: {exc}")

        if not raw_diff:
            row_errors.append(f"Row {excel_row}: Difficulty is missing.")
        elif raw_diff not in VALID_DIFFICULTIES:
            row_errors.append(
                f"Row {excel_row}: Difficulty must be Easy, Medium or Hard."
            )

        if canonical_url:
            if canonical_url in seen_urls:
                row_errors.append(
                    f"Row {excel_row}: Duplicate LeetCode Problem URL (already appears on Row {seen_urls[canonical_url]})."
                )
            else:
                seen_urls[canonical_url] = excel_row

        in_window = seq <= ctx.total_days
        comp_day = seq if in_window else None
        comp_date = (
            comp_settings.start_date + timedelta(days=seq - 1) if in_window else None
        )

        existing_info: AdminExcelExistingChallengeInfo | None = None
        if in_window and comp_day is not None:
            if slug and slug in existing_by_slug:
                same_slug_ch = existing_by_slug[slug]
                if same_slug_ch.day_number != comp_day:
                    row_errors.append(
                        f"Row {excel_row}: LeetCode problem is already scheduled on Day {same_slug_ch.day_number} ({same_slug_ch.title})."
                    )

            existing_ch = existing_by_day.get(comp_day)
            if existing_ch is not None:
                sub_cnt = sub_count_by_challenge.get(existing_ch.id, 0)
                is_opened_or_past = (ctx.status == "completed") or (
                    ctx.status == "active" and existing_ch.challenge_date <= ctx.today_local
                )
                is_protected = (sub_cnt > 0) or is_opened_or_past
                protection_reason: str | None = None
                if sub_cnt > 0:
                    protection_reason = (
                        f"Has {sub_cnt} student submission(s); historical competition data cannot be overwritten."
                    )
                elif is_opened_or_past:
                    protection_reason = (
                        "Already published/past competition day; protected from bulk overwrite."
                    )
                existing_info = AdminExcelExistingChallengeInfo(
                    challenge_id=existing_ch.id,
                    day_number=existing_ch.day_number,
                    challenge_date=existing_ch.challenge_date,
                    title=existing_ch.title,
                    difficulty=existing_ch.difficulty,  # type: ignore[arg-type]
                    leetcode_url=existing_ch.leetcode_url,
                    submission_count=sub_cnt,
                    is_protected=is_protected,
                    protection_reason=protection_reason,
                )

        is_valid = len(row_errors) == 0
        if not in_window:
            import_status = "Extra (Skipped)" if is_valid else "Extra (Invalid)"
            row_warnings.append(
                f"Exceeds the {ctx.total_days}-day competition duration and will not be imported."
            )
        elif not is_valid:
            import_status = "Invalid"
        elif existing_info is not None:
            import_status = (
                "Protected Conflict" if existing_info.is_protected else "Conflict"
            )
        else:
            import_status = "Ready"

        parsed_rows.append(
            _ParsedRow(
                excel_row=excel_row,
                sequence_index=seq,
                competition_day=comp_day,
                competition_date=comp_date,
                title=title,
                raw_url=raw_url,
                canonical_url=canonical_url,
                slug=slug,
                difficulty=raw_diff,
                topic=topic,
                summary=summary,
                internal_notes=notes,
                errors=row_errors,
                warnings=row_warnings,
                is_valid=is_valid,
                import_status=import_status,
                existing_challenge=existing_info,
            )
        )

    wb.close()

    if seq == 0:
        workbook_errors.append("The uploaded Excel file contains no problem rows.")

    in_window_rows = [r for r in parsed_rows if r.competition_day is not None]
    extra_rows = [r for r in parsed_rows if r.competition_day is None]

    valid_total = sum(1 for r in parsed_rows if r.is_valid)
    invalid_total = sum(1 for r in parsed_rows if not r.is_valid)
    invalid_in_window = sum(1 for r in in_window_rows if not r.is_valid)

    ready_rows = [r for r in in_window_rows if r.import_status == "Ready"]
    conflict_rows = [
        r for r in in_window_rows if r.import_status in ("Conflict", "Protected Conflict")
    ]
    replaceable_conflicts = [r for r in in_window_rows if r.import_status == "Conflict"]
    protected_conflicts = [r for r in in_window_rows if r.import_status == "Protected Conflict"]

    occupied_or_planned_days = set(existing_by_day.keys()) | {
        r.competition_day for r in ready_rows if r.competition_day is not None
    }
    remaining_empty_slots = sum(
        1 for d in range(1, ctx.total_days + 1) if d not in occupied_or_planned_days
    )
    extra_valid_skipped = sum(1 for r in extra_rows if r.is_valid)
    if extra_rows:
        warnings.append(
            f"{len(extra_rows)} row(s) exceed the {ctx.total_days}-day competition schedule and will not be imported."
        )
    if invalid_in_window > 0:
        warnings.append(
            f"{invalid_in_window} row(s) inside Days 1–{ctx.total_days} contain validation errors. "
            "Later problems will NOT be shifted into earlier days."
        )

    preview_rows = [
        AdminExcelPreviewRow(
            excel_row=r.excel_row,
            sequence_index=r.sequence_index,
            competition_day=r.competition_day,
            competition_date=r.competition_date,
            title=r.title or "(Missing Title)",
            leetcode_url=r.canonical_url or r.raw_url,
            slug=r.slug,
            difficulty=r.difficulty or "(Missing)",
            topic=r.topic,
            summary=r.summary,
            internal_notes=r.internal_notes,
            import_status=r.import_status,  # type: ignore[arg-type]
            is_valid=r.is_valid,
            errors=r.errors,
            warnings=r.warnings,
            existing_challenge=r.existing_challenge,
        )
        for r in parsed_rows
    ]

    preview = AdminExcelImportPreviewData(
        filename=cleaned_name,
        competition_start_date=comp_settings.start_date,
        competition_end_date=comp_settings.end_date,
        total_competition_days=ctx.total_days,
        total_non_empty_rows=seq,
        blank_rows_ignored=blank_rows_ignored,
        valid_problems_detected=valid_total,
        invalid_rows_count=invalid_total,
        invalid_in_window_count=invalid_in_window,
        problems_to_schedule=len(ready_rows) + len(conflict_rows),
        conflicts_count=len(conflict_rows),
        replaceable_conflicts_count=len(replaceable_conflicts),
        protected_conflicts_count=len(protected_conflicts),
        remaining_empty_slots=remaining_empty_slots,
        extra_problems_skipped=extra_valid_skipped,
        workbook_errors=workbook_errors,
        warnings=warnings,
        can_commit_cleanly=(
            len(workbook_errors) == 0
            and invalid_in_window == 0
            and len(conflict_rows) == 0
            and len(ready_rows) > 0
        ),
        requires_conflict_decision=len(conflict_rows) > 0,
        rows=preview_rows,
    )
    return preview, parsed_rows


def preview_excel_bulk_upload(
    db: Session,
    *,
    filename: str,
    file_bytes: bytes,
    now_utc: datetime,
) -> AdminExcelImportPreviewData:
    """Parse and validate an Excel workbook against saved competition settings without mutating the DB."""
    preview, _ = _inspect_workbook(
        db, filename=filename, file_bytes=file_bytes, now_utc=now_utc
    )
    return preview


def commit_excel_bulk_upload(
    db: Session,
    *,
    admin: Admin,
    filename: str,
    file_bytes: bytes,
    now_utc: datetime,
    conflict_mode: Literal["cancel", "skip_conflicts", "replace_future"] = "cancel",
    skip_invalid_rows: bool = False,
) -> AdminExcelImportCommitResult:
    """Validate and atomically persist imported Excel challenges inside a single DB transaction."""
    if conflict_mode == "cancel":
        # Preview may still succeed without conflicts; only cancel when conflicts exist.
        pass

    preview, parsed_rows = _inspect_workbook(
        db, filename=filename, file_bytes=file_bytes, now_utc=now_utc
    )

    if preview.workbook_errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=" ".join(preview.workbook_errors),
        )

    if preview.invalid_in_window_count > 0 and not skip_invalid_rows:
        first_errors = [
            err
            for row in parsed_rows
            if row.competition_day is not None
            for err in row.errors
        ][:5]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Import blocked due to validation errors: " + " | ".join(first_errors),
        )

    in_window_rows = [r for r in parsed_rows if r.competition_day is not None]
    if preview.conflicts_count > 0 and conflict_mode == "cancel":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"{preview.conflicts_count} competition day(s) already have scheduled challenges. "
                "Choose skip_conflicts or replace_future (for eligible unsubmitted future days) to proceed."
            ),
        )

    if preview.protected_conflicts_count > 0 and conflict_mode == "replace_future":
        protected_days = [
            f"Day {r.competition_day}"
            for r in in_window_rows
            if r.import_status == "Protected Conflict"
        ]
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot replace protected competition day(s) with submissions or opened windows: "
                f"{', '.join(protected_days)}. Choose Skip Conflicts instead."
            ),
        )

    created_count = 0
    replaced_count = 0
    skipped_conflicts_count = 0
    skipped_invalid_count = 0
    scheduled_days: list[int] = []
    authoritative_utc = ensure_utc(now_utc)

    try:
        for row in in_window_rows:
            if row.competition_day is None or row.competition_date is None:
                continue
            if not row.is_valid:
                skipped_invalid_count += 1
                continue

            assert row.canonical_url is not None and row.slug is not None
            summary_text = row.summary or f"Solve {row.title} on LeetCode."
            topic_text = row.topic or "General"
            notes_text = row.internal_notes or ""

            if row.import_status == "Protected Conflict":
                skipped_conflicts_count += 1
                continue

            if row.import_status == "Conflict":
                if conflict_mode == "skip_conflicts":
                    skipped_conflicts_count += 1
                    continue
                if conflict_mode == "replace_future" and row.existing_challenge is not None:
                    existing_ch = db.get(Challenge, row.existing_challenge.challenge_id)
                    if existing_ch is None:
                        raise HTTPException(
                            status_code=status.HTTP_409_CONFLICT,
                            detail=f"Conflicting challenge on Day {row.competition_day} vanished concurrently.",
                        )
                    existing_ch.title = row.title
                    existing_ch.leetcode_url = row.canonical_url
                    existing_ch.slug = row.slug
                    existing_ch.difficulty = row.difficulty
                    existing_ch.topic = topic_text
                    existing_ch.summary = summary_text
                    existing_ch.internal_notes = notes_text
                    existing_ch.schedule_status = "scheduled"
                    existing_ch.updated_by_admin_id = admin.id
                    existing_ch.updated_at = authoritative_utc
                    replaced_count += 1
                    scheduled_days.append(row.competition_day)
                continue

            candidate_id = f"dec-day-{row.competition_day}"
            if db.get(Challenge, candidate_id) is not None:
                candidate_id = f"day-{row.competition_day}-{uuid.uuid4().hex[:8]}"

            challenge = Challenge(
                id=candidate_id,
                day_number=row.competition_day,
                challenge_date=row.competition_date,
                title=row.title,
                leetcode_number=row.competition_day,
                slug=row.slug,
                leetcode_url=row.canonical_url,
                difficulty=row.difficulty,
                topic=topic_text,
                estimated_time="25 min",
                summary=summary_text,
                hint="Analyze constraints and edge cases carefully.",
                schedule_status="scheduled",
                internal_notes=notes_text,
                created_by_admin_id=admin.id,
                updated_by_admin_id=admin.id,
                created_at=authoritative_utc,
                updated_at=authoritative_utc,
            )
            db.add(challenge)
            created_count += 1
            scheduled_days.append(row.competition_day)

        db.flush()

        total_scheduled_days_in_db = int(
            db.scalar(
                select(func.count(Challenge.id)).where(
                    Challenge.day_number >= 1,
                    Challenge.day_number <= preview.total_competition_days,
                )
            )
            or 0
        )
        remaining_empty_slots = max(
            0, preview.total_competition_days - total_scheduled_days_in_db
        )
        imported_total = created_count + replaced_count

        if imported_total > 0:
            if len(scheduled_days) == 1:
                day_range_label = f"Day {scheduled_days[0]}"
            elif scheduled_days == list(
                range(scheduled_days[0], scheduled_days[0] + len(scheduled_days))
            ):
                day_range_label = f"Days {scheduled_days[0]}–{scheduled_days[-1]}"
            else:
                day_range_label = f"Days {', '.join(str(d) for d in scheduled_days)}"
            summary_message = (
                f"Successfully scheduled {imported_total} problem"
                f"{'s' if imported_total != 1 else ''} across competition {day_range_label}. "
                f"{remaining_empty_slots} competition day"
                f"{'s' if remaining_empty_slots != 1 else ''} remain unscheduled."
            )
        else:
            summary_message = (
                f"No new challenges were scheduled (skipped {skipped_conflicts_count} conflict(s)). "
                f"{remaining_empty_slots} competition day(s) remain unscheduled."
            )

        db.add(
            AuditLog(
                admin_id=admin.id,
                admin_name=admin.name,
                admin_role=_role_label(admin.role),
                action="CHALLENGES_BULK_IMPORTED",
                module="Problem Management",
                affected_record=f"{imported_total} challenge(s) from {preview.filename}",
                description=(
                    f"{admin.name} imported {imported_total} problem(s) from Excel '{preview.filename}' "
                    f"(created={created_count}, replaced={replaced_count}, skipped_conflicts={skipped_conflicts_count}, "
                    f"skipped_invalid={skipped_invalid_count}, extra_ignored={preview.extra_problems_skipped})."
                ),
            )
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except (SQLAlchemyError, Exception) as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist bulk Excel challenge import. All changes were rolled back.",
        ) from exc

    return AdminExcelImportCommitResult(
        imported_count=imported_total,
        created_count=created_count,
        replaced_count=replaced_count,
        skipped_conflicts_count=skipped_conflicts_count,
        skipped_invalid_count=skipped_invalid_count,
        extra_problems_skipped=preview.extra_problems_skipped,
        remaining_empty_slots=remaining_empty_slots,
        total_competition_days=preview.total_competition_days,
        scheduled_days=scheduled_days,
        summary_message=summary_message,
    )
