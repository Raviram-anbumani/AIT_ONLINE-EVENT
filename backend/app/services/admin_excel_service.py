"""Excel template generation (17 columns), validation, First-N-For-N ordering, and transactional bulk import."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from io import BytesIO
import re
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

from app.core.arena_config import LANGUAGE_MAP, normalize_enabled_languages
from app.core.rbac import AdminRole
from app.core.time_ist import compute_competition_context, ensure_utc
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.coding_session import CodingSession
from app.models.excel_import_batch import ExcelImportBatch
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

ALL_CANONICAL_COLUMNS = (
    "Problem Title",
    "Difficulty",
    "LeetCode URL",
    "Problem Description",
    "Input Format",
    "Output Format",
    "Constraints",
    "Example Input",
    "Example Output",
    "Example Explanation",
    "Supported Languages",
    "C Starter Code",
    "C++ Starter Code",
    "Java Starter Code",
    "Python 3 Starter Code",
    "JavaScript Starter Code",
    "Additional Notes",
)

HEADER_ALIASES: dict[str, str] = {
    "problem title": "Problem Title",
    "title": "Problem Title",
    "difficulty": "Difficulty",
    "leetcode url": "LeetCode URL",
    "leetcode problem url": "LeetCode URL",
    "problem description": "Problem Description",
    "student-visible summary": "Problem Description",
    "description": "Problem Description",
    "input format": "Input Format",
    "output format": "Output Format",
    "constraints": "Constraints",
    "example input": "Example Input",
    "example output": "Example Output",
    "example explanation": "Example Explanation",
    "supported languages": "Supported Languages",
    "c starter code": "C Starter Code",
    "c++ starter code": "C++ Starter Code",
    "cpp starter code": "C++ Starter Code",
    "java starter code": "Java Starter Code",
    "python 3 starter code": "Python 3 Starter Code",
    "python3 starter code": "Python 3 Starter Code",
    "javascript starter code": "JavaScript Starter Code",
    "additional notes": "Additional Notes",
    "internal club notes": "Additional Notes",
    "topic / pattern": "Topic / Pattern",
}

LANGUAGE_TOKEN_MAP = {
    "c": "c",
    "cpp": "cpp",
    "c++": "cpp",
    "java": "java",
    "python": "python3",
    "python3": "python3",
    "python 3": "python3",
    "js": "javascript",
    "javascript": "javascript",
}

VALID_DIFFICULTIES = frozenset({"Easy", "Medium", "Hard"})

TEMPLATE_EXAMPLES = (
    (
        "Two Sum",
        "Easy",
        "https://leetcode.com/problems/two-sum/",
        "Given an array of integers `nums` and an integer `target`, return indices of the two numbers such that they add up to `target`.",
        "First line contains integers nums; second line contains target.",
        "Return two distinct 0-based indices.",
        "2 <= nums.length <= 10^4\n-10^9 <= nums[i] <= 10^9",
        "nums = [2,7,11,15], target = 9",
        "[0,1]",
        "Because nums[0] + nums[1] == 9, return [0, 1].",
        "C, C++, Java, Python 3, JavaScript",
        "int* twoSum(int* nums, int numsSize, int target, int* returnSize) {\n    // Write C solution\n}",
        "class Solution {\npublic:\n    vector<int> twoSum(vector<int>& nums, int target) {\n        \n    }\n};",
        "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        return new int[]{};\n    }\n}",
        "class Solution:\n    def twoSum(self, nums: list[int], target: int) -> list[int]:\n        pass",
        "var twoSum = function(nums, target) {\n    \n};",
        "Example row 1 (replace or clear before uploading your actual contest set).",
    ),
    (
        "Longest Substring Without Repeating Characters",
        "Medium",
        "https://leetcode.com/problems/longest-substring-without-repeating-characters/",
        "Given a string `s`, find the length of the **longest substring** without repeating characters.",
        "Single string s consisting of ASCII characters.",
        "Integer representing maximum unique-character window length.",
        "0 <= s.length <= 5 * 10^4",
        's = "abcabcbb"',
        "3",
        'The answer is "abc", with length 3.',
        "Python 3, C++, Java",
        "",
        "class Solution {\npublic:\n    int lengthOfLongestSubstring(string s) {\n        return 0;\n    }\n};",
        "",
        "class Solution:\n    def lengthOfLongestSubstring(self, s: str) -> int:\n        pass",
        "",
        "Example row 2 (replace or clear before upload).",
    ),
)


@dataclass
class _ParsedRow:
    excel_row: int
    sequence_index: int
    valid_sequence_index: int | None
    competition_day: int | None
    competition_date: date | None
    title: str
    raw_url: str
    canonical_url: str | None
    slug: str | None
    difficulty: str
    topic: str
    summary: str
    input_format: str
    output_format: str
    constraints_text: str
    example_input: str
    example_output: str
    example_explanation: str
    supported_languages: list[str] = field(default_factory=list)
    starter_code: dict[str, str] = field(default_factory=dict)
    internal_notes: str = ""
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    is_valid: bool = False
    import_status: str = "Invalid"
    existing_challenge: AdminExcelExistingChallengeInfo | None = None


def _role_label(role: str) -> str:
    return "Super Admin" if role == AdminRole.SUPER_ADMIN.value else "Club Admin"


def build_problems_excel_template() -> bytes:
    """Build the 17-column Decade Dash .xlsx upload template with Problems & Instructions sheets."""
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
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"

    for row_idx, row_values in enumerate(TEMPLATE_EXAMPLES, start=2):
        ws.append(list(row_values))
        for col_idx in range(1, len(ALL_CANONICAL_COLUMNS) + 1):
            c = ws.cell(row=row_idx, column=col_idx)
            c.fill = example_fill
            c.font = body_font
            c.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            c.border = cell_border
        ws.row_dimensions[row_idx].height = 46

    widths = [28, 14, 46, 48, 30, 30, 30, 28, 20, 34, 30, 32, 32, 32, 32, 32, 34]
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
    diff_validation.add("B2:B1000")

    inst = wb.create_sheet(title="Instructions")
    inst_rows = [
        ("Decade Dash — 17-Column Bulk Problem Upload Instructions", ""),
        ("Ordering & First-N Assignment", "Valid problem rows are assigned strictly in original order: the first N VALID problems become Days 1..N."),
        ("Excess Problems (P > N)", "Valid problems beyond the configured N competition days are safely saved into the Admin Problem Pool without changing event dates."),
        ("Fewer Problems (P < N)", "Remaining competition days P+1..N stay Unassigned / Missing; problems are never duplicated."),
        ("Validation", "Every row is validated cleanly; invalid rows are flagged clearly and never consume a day slot."),
        ("Admin-Only LeetCode URL", "LeetCode URLs are strictly stored for Admin manual verification and are NEVER exposed to students."),
        ("", ""),
        ("Required Columns", "Problem Title, Difficulty (Easy/Medium/Hard), LeetCode URL, Problem Description"),
        ("Optional Columns", "Input Format, Output Format, Constraints, Example Input, Example Output, Example Explanation, Supported Languages, C/C++/Java/Python 3/JavaScript Starter Code, Additional Notes"),
    ]
    for r_idx, (col_a, col_b) in enumerate(inst_rows, start=1):
        c1 = inst.cell(row=r_idx, column=1, value=col_a)
        c2 = inst.cell(row=r_idx, column=2, value=col_b)
        c1.alignment = Alignment(vertical="top", wrap_text=True)
        c2.alignment = Alignment(vertical="top", wrap_text=True)
        if r_idx == 1:
            c1.fill = header_fill
            c2.fill = header_fill
            c1.font = header_font
            c2.font = header_font
        else:
            c1.font = Font(name="Calibri", size=11, bold=True, color="252640")
            c2.font = body_font
    inst.column_dimensions["A"].width = 34
    inst.column_dimensions["B"].width = 88

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _cell_str(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _parse_supported_languages_cell(raw: str, default_langs: list[str]) -> tuple[list[str], str | None]:
    if not raw.strip():
        return list(default_langs), None
    tokens = [tok.strip().lower() for tok in re.split(r"[,;|]+", raw) if tok.strip()]
    resolved: list[str] = []
    invalid: list[str] = []
    for tok in tokens:
        mapped = LANGUAGE_TOKEN_MAP.get(tok)
        if mapped and mapped in LANGUAGE_MAP:
            if mapped not in resolved:
                resolved.append(mapped)
        else:
            invalid.append(tok)
    if invalid:
        return list(default_langs), f"Unsupported language token(s): {', '.join(invalid)}"
    if not resolved:
        return list(default_langs), "Supported Languages must name at least one valid language."
    return normalize_enabled_languages(resolved), None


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
    default_langs = normalize_enabled_languages(comp_settings.supported_languages_json)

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
                pooled_count=0,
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

    header_map: dict[str, int] = {}
    unexpected_headers: list[str] = []
    has_description_col = False
    for col_idx in range(1, ws.max_column + 1):
        raw_hdr = _cell_str(ws.cell(row=1, column=col_idx).value)
        if not raw_hdr:
            continue
        canonical_hdr = HEADER_ALIASES.get(raw_hdr.lower())
        if canonical_hdr is None:
            unexpected_headers.append(raw_hdr)
        elif canonical_hdr in header_map:
            unexpected_headers.append(f"Duplicate column '{raw_hdr}'")
        else:
            header_map[canonical_hdr] = col_idx
            if raw_hdr.lower() == "problem description":
                has_description_col = True

    required_hdrs = ("Problem Title", "Difficulty", "LeetCode URL")
    missing_required = [col for col in required_hdrs if col not in header_map]
    if missing_required:
        workbook_errors.append(
            f"Missing required column(s): {', '.join(missing_required)}."
        )
    if unexpected_headers:
        workbook_errors.append(
            f"Unexpected column header(s): {', '.join(unexpected_headers)}."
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
                pooled_count=0,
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

    scheduled_challenges = list(
        db.scalars(
            select(Challenge).where(
                Challenge.schedule_status.in_(("scheduled", "draft")),
                Challenge.day_number.is_not(None),
            )
        ).all()
    )
    sub_counts_rows = db.execute(
        select(Submission.challenge_id, func.count(Submission.id)).group_by(Submission.challenge_id)
    ).all()
    sub_count_by_challenge: dict[str, int] = {
        str(cid): int(cnt or 0) for cid, cnt in sub_counts_rows
    }
    existing_by_day: dict[int, Challenge] = {
        int(ch.day_number): ch for ch in scheduled_challenges if ch.day_number is not None
    }
    existing_by_slug: dict[str, Challenge] = {
        ch.slug.lower(): ch for ch in scheduled_challenges
    }
    pool_challenges_existing = list(
        db.scalars(
            select(Challenge).where(Challenge.schedule_status == "pool")
        ).all()
    )
    existing_pool_by_slug: dict[str, Challenge] = {
        ch.slug.lower(): ch for ch in pool_challenges_existing
    }

    def _get_col(row_i: int, col_name: str) -> str:
        col_i = header_map.get(col_name)
        if col_i is None:
            return ""
        return _cell_str(ws.cell(row=row_i, column=col_i).value)

    parsed_rows: list[_ParsedRow] = []
    seen_urls: dict[str, int] = {}
    blank_rows_ignored = 0
    seq = 0
    valid_seq = 0

    for excel_row in range(2, ws.max_row + 1):
        title = _get_col(excel_row, "Problem Title")
        raw_diff = _get_col(excel_row, "Difficulty")
        raw_url = _get_col(excel_row, "LeetCode URL")
        description = _get_col(excel_row, "Problem Description")
        input_format = _get_col(excel_row, "Input Format")
        output_format = _get_col(excel_row, "Output Format")
        constraints_text = _get_col(excel_row, "Constraints")
        ex_in = _get_col(excel_row, "Example Input")
        ex_out = _get_col(excel_row, "Example Output")
        ex_exp = _get_col(excel_row, "Example Explanation")
        langs_raw = _get_col(excel_row, "Supported Languages")
        c_starter = _get_col(excel_row, "C Starter Code")
        cpp_starter = _get_col(excel_row, "C++ Starter Code")
        java_starter = _get_col(excel_row, "Java Starter Code")
        py_starter = _get_col(excel_row, "Python 3 Starter Code")
        js_starter = _get_col(excel_row, "JavaScript Starter Code")
        notes = _get_col(excel_row, "Additional Notes")
        topic = _get_col(excel_row, "Topic / Pattern")

        if not any(
            (
                title,
                raw_diff,
                raw_url,
                description,
                input_format,
                output_format,
                constraints_text,
                ex_in,
                ex_out,
                ex_exp,
                langs_raw,
                c_starter,
                cpp_starter,
                java_starter,
                py_starter,
                js_starter,
                notes,
                topic,
            )
        ):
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
            row_errors.append(f"Row {excel_row}: LeetCode URL is missing.")
        else:
            try:
                canonical_url, slug = parse_and_validate_leetcode_problem_url(raw_url)
            except ValueError as exc:
                row_errors.append(f"Row {excel_row}: {exc}")

        if not raw_diff:
            row_errors.append(f"Row {excel_row}: Difficulty is missing.")
        elif raw_diff not in VALID_DIFFICULTIES:
            row_errors.append(f"Row {excel_row}: Difficulty must be Easy, Medium or Hard.")

        if has_description_col and len(description.strip()) < 5:
            row_errors.append(
                f"Row {excel_row}: Problem Description is required (minimum 5 characters)."
            )

        parsed_langs, lang_err = _parse_supported_languages_cell(langs_raw, default_langs)
        if lang_err:
            row_errors.append(f"Row {excel_row}: {lang_err}")

        if canonical_url:
            if canonical_url in seen_urls:
                row_errors.append(
                    f"Row {excel_row}: Duplicate LeetCode URL (already appears on Row {seen_urls[canonical_url]})."
                )
            else:
                seen_urls[canonical_url] = excel_row

        starter_map: dict[str, str] = {}
        if c_starter:
            starter_map["c"] = c_starter
        if cpp_starter:
            starter_map["cpp"] = cpp_starter
        if java_starter:
            starter_map["java"] = java_starter
        if py_starter:
            starter_map["python3"] = py_starter
        if js_starter:
            starter_map["javascript"] = js_starter

        is_valid = len(row_errors) == 0
        comp_day: int | None = None
        comp_date: date | None = None
        row_valid_seq: int | None = None
        existing_info: AdminExcelExistingChallengeInfo | None = None

        if is_valid and slug:
            pool_match = existing_pool_by_slug.get(slug.lower())
            if pool_match is not None:
                row_errors.append(
                    f"Row {excel_row}: Problem URL is already queued in Problem Pool ({pool_match.title})."
                )
                is_valid = False

        if is_valid:
            candidate_valid_seq = valid_seq + 1
            if candidate_valid_seq <= ctx.total_days:
                candidate_day = candidate_valid_seq
                candidate_date = comp_settings.start_date + timedelta(days=candidate_valid_seq - 1)
                if slug and slug.lower() in existing_by_slug:
                    same_slug_ch = existing_by_slug[slug.lower()]
                    if same_slug_ch.day_number != candidate_day:
                        row_errors.append(
                            f"Row {excel_row}: Problem URL is already scheduled on Day {same_slug_ch.day_number} ({same_slug_ch.title})."
                        )
                        is_valid = False
            else:
                candidate_day = None
                candidate_date = None
                if slug and slug.lower() in existing_by_slug:
                    same_slug_ch = existing_by_slug[slug.lower()]
                    row_errors.append(
                        f"Row {excel_row}: Problem URL is already scheduled on Day {same_slug_ch.day_number} ({same_slug_ch.title})."
                    )
                    is_valid = False

            if is_valid:
                valid_seq = candidate_valid_seq
                row_valid_seq = valid_seq
                comp_day = candidate_day
                comp_date = candidate_date
                if comp_day is not None and comp_date is not None:
                    existing_ch = existing_by_day.get(comp_day)
                if is_valid and existing_ch is not None:
                    sub_cnt = sub_count_by_challenge.get(existing_ch.id, 0)
                    is_opened_or_past = (ctx.status == "completed") or (
                        ctx.status == "active"
                        and existing_ch.challenge_date is not None
                        and existing_ch.challenge_date <= ctx.today_local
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
                        day_number=int(existing_ch.day_number or comp_day),
                        challenge_date=existing_ch.challenge_date or comp_date,
                        title=existing_ch.title,
                        difficulty=existing_ch.difficulty,  # type: ignore[arg-type]
                        leetcode_url=existing_ch.leetcode_url,
                        submission_count=sub_cnt,
                        is_protected=is_protected,
                        protection_reason=protection_reason,
                    )

        if not is_valid:
            import_status = "Invalid"
        elif row_valid_seq is not None and row_valid_seq > ctx.total_days:
            import_status = "Queued (Pool)"
            row_warnings.append(
                f"Exceeds {ctx.total_days} competition days — will be saved into the Admin Problem Pool without changing dates."
            )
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
                valid_sequence_index=row_valid_seq,
                competition_day=comp_day,
                competition_date=comp_date,
                title=title,
                raw_url=raw_url,
                canonical_url=canonical_url,
                slug=slug,
                difficulty=raw_diff,
                topic=topic or "General",
                summary=description,
                input_format=input_format,
                output_format=output_format,
                constraints_text=constraints_text,
                example_input=ex_in,
                example_output=ex_out,
                example_explanation=ex_exp,
                supported_languages=parsed_langs,
                starter_code=starter_map,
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

    valid_total = sum(1 for r in parsed_rows if r.is_valid)
    invalid_total = sum(1 for r in parsed_rows if not r.is_valid)

    ready_rows = [r for r in parsed_rows if r.import_status == "Ready"]
    pooled_rows = [r for r in parsed_rows if r.import_status == "Queued (Pool)"]
    conflict_rows = [
        r for r in parsed_rows if r.import_status in ("Conflict", "Protected Conflict")
    ]
    replaceable_conflicts = [r for r in parsed_rows if r.import_status == "Conflict"]
    protected_conflicts = [r for r in parsed_rows if r.import_status == "Protected Conflict"]

    occupied_or_planned_days = set(existing_by_day.keys()) | {
        r.competition_day for r in ready_rows if r.competition_day is not None
    }
    remaining_empty_slots = sum(
        1 for d in range(1, ctx.total_days + 1) if d not in occupied_or_planned_days
    )
    if pooled_rows:
        warnings.append(
            f"{len(pooled_rows)} valid problem(s) exceed the {ctx.total_days}-day schedule and will be stored in the Problem Pool."
        )
    if invalid_total > 0:
        warnings.append(
            f"{invalid_total} row(s) contain validation errors. Only the first {ctx.total_days} VALID rows in original order are assigned to Days 1–{ctx.total_days}."
        )

    preview_rows = [
        AdminExcelPreviewRow(
            excel_row=r.excel_row,
            sequence_index=r.sequence_index,
            valid_sequence_index=r.valid_sequence_index,
            competition_day=r.competition_day,
            competition_date=r.competition_date,
            title=r.title or "(Missing Title)",
            leetcode_url=r.canonical_url or r.raw_url,
            slug=r.slug,
            difficulty=r.difficulty or "(Missing)",
            topic=r.topic,
            summary=r.summary,
            input_format=r.input_format,
            output_format=r.output_format,
            constraints_text=r.constraints_text,
            example_input=r.example_input,
            example_output=r.example_output,
            example_explanation=r.example_explanation,
            supported_languages=r.supported_languages,
            starter_code=r.starter_code,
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
        invalid_in_window_count=invalid_total,
        problems_to_schedule=len(ready_rows) + len(conflict_rows),
        pooled_count=len(pooled_rows),
        conflicts_count=len(conflict_rows),
        replaceable_conflicts_count=len(replaceable_conflicts),
        protected_conflicts_count=len(protected_conflicts),
        remaining_empty_slots=remaining_empty_slots,
        extra_problems_skipped=len(pooled_rows),
        workbook_errors=workbook_errors,
        warnings=warnings,
        can_commit_cleanly=(
            len(workbook_errors) == 0
            and invalid_total == 0
            and len(conflict_rows) == 0
            and (len(ready_rows) > 0 or len(pooled_rows) > 0)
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
    """Validate and atomically assign First-N valid problems to Days 1..N and overflow to Problem Pool."""
    preview, parsed_rows = _inspect_workbook(
        db, filename=filename, file_bytes=file_bytes, now_utc=now_utc
    )

    if preview.workbook_errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=" ".join(preview.workbook_errors),
        )

    if preview.invalid_rows_count > 0 and not skip_invalid_rows:
        first_errors = [
            err
            for row in parsed_rows
            if not row.is_valid
            for err in row.errors
        ][:5]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Import blocked due to validation errors: " + " | ".join(first_errors),
        )

    if preview.conflicts_count > 0 and conflict_mode == "cancel":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"{preview.conflicts_count} competition day(s) already have scheduled challenges. "
                "Choose skip_conflicts or replace_future to proceed."
            ),
        )

    if preview.protected_conflicts_count > 0 and conflict_mode == "replace_future":
        protected_days = [
            f"Day {r.competition_day}"
            for r in parsed_rows
            if r.import_status == "Protected Conflict"
        ]
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot replace protected competition day(s): {', '.join(protected_days)}."
            ),
        )

    batch_id = str(uuid.uuid4())
    created_count = 0
    pooled_count = 0
    replaced_count = 0
    skipped_conflicts_count = 0
    skipped_invalid_count = 0
    scheduled_days: list[int] = []
    authoritative_utc = ensure_utc(now_utc)
    next_pool = int(db.scalar(select(func.coalesce(func.max(Challenge.pool_order), 0))) or 0) + 1

    try:
        for row in parsed_rows:
            if not row.is_valid:
                skipped_invalid_count += 1
                continue

            assert row.canonical_url is not None and row.slug is not None
            summary_text = row.summary.strip() or f"Solve {row.title} inside Decade Dash Coding Arena."
            examples_list = (
                [{"input": row.example_input, "output": row.example_output, "explanation": row.example_explanation}]
                if any((row.example_input, row.example_output, row.example_explanation))
                else []
            )

            # Pool overflow (P > N)
            if row.import_status == "Queued (Pool)" or row.competition_day is None or row.competition_date is None:
                db.add(
                    Challenge(
                        id=f"pool-{uuid.uuid4().hex[:10]}",
                        day_number=None,
                        challenge_date=None,
                        pool_order=next_pool,
                        import_batch_id=batch_id,
                        title=row.title,
                        leetcode_number=0,
                        slug=row.slug,
                        leetcode_url=row.canonical_url,
                        difficulty=row.difficulty,
                        topic=row.topic or "General",
                        estimated_time="25 min",
                        summary=summary_text,
                        hint="Analyze problem constraints and edge cases carefully.",
                        input_format=row.input_format,
                        output_format=row.output_format,
                        examples_json=examples_list,
                        constraints_text=row.constraints_text,
                        supported_languages_json=row.supported_languages or None,
                        starter_code_json=row.starter_code or None,
                        schedule_status="pool",
                        internal_notes=row.internal_notes or "",
                        created_by_admin_id=admin.id,
                        updated_by_admin_id=admin.id,
                        created_at=authoritative_utc,
                        updated_at=authoritative_utc,
                    )
                )
                next_pool += 1
                pooled_count += 1
                continue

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
                    has_refs = (
                        int(
                            db.scalar(
                                select(func.count(Submission.id)).where(
                                    Submission.challenge_id == existing_ch.id
                                )
                            )
                            or 0
                        )
                        > 0
                        or int(
                            db.scalar(
                                select(func.count(CodingSession.id)).where(
                                    CodingSession.challenge_id == existing_ch.id
                                )
                            )
                            or 0
                        )
                        > 0
                    )
                    if not has_refs:
                        existing_ch.title = row.title
                        existing_ch.leetcode_url = row.canonical_url
                        existing_ch.slug = row.slug
                        existing_ch.difficulty = row.difficulty
                        existing_ch.topic = row.topic or "General"
                        existing_ch.summary = summary_text
                        existing_ch.input_format = row.input_format
                        existing_ch.output_format = row.output_format
                        existing_ch.examples_json = examples_list
                        existing_ch.constraints_text = row.constraints_text
                        existing_ch.supported_languages_json = row.supported_languages or None
                        existing_ch.starter_code_json = row.starter_code or None
                        existing_ch.internal_notes = row.internal_notes or ""
                        existing_ch.import_batch_id = batch_id
                        existing_ch.schedule_status = "scheduled"
                        existing_ch.updated_by_admin_id = admin.id
                        existing_ch.updated_at = authoritative_utc
                    else:
                        existing_ch.day_number = None
                        existing_ch.challenge_date = None
                        existing_ch.schedule_status = "archived"
                        existing_ch.archived_at = authoritative_utc
                        existing_ch.updated_by_admin_id = admin.id
                        existing_ch.updated_at = authoritative_utc
                        db.flush()
                        db.add(
                            Challenge(
                                id=f"day-{row.competition_day}-{uuid.uuid4().hex[:8]}",
                                day_number=row.competition_day,
                                challenge_date=row.competition_date,
                                import_batch_id=batch_id,
                                title=row.title,
                                leetcode_number=0,
                                slug=row.slug,
                                leetcode_url=row.canonical_url,
                                difficulty=row.difficulty,
                                topic=row.topic or "General",
                                estimated_time="25 min",
                                summary=summary_text,
                                hint="Analyze problem constraints and edge cases carefully.",
                                input_format=row.input_format,
                                output_format=row.output_format,
                                examples_json=examples_list,
                                constraints_text=row.constraints_text,
                                supported_languages_json=row.supported_languages or None,
                                starter_code_json=row.starter_code or None,
                                schedule_status="scheduled",
                                internal_notes=row.internal_notes or "",
                                created_by_admin_id=admin.id,
                                updated_by_admin_id=admin.id,
                                created_at=authoritative_utc,
                                updated_at=authoritative_utc,
                            )
                        )
                    replaced_count += 1
                    scheduled_days.append(row.competition_day)
                continue

            candidate_id = f"dec-day-{row.competition_day}"
            if db.get(Challenge, candidate_id) is not None:
                candidate_id = f"day-{row.competition_day}-{uuid.uuid4().hex[:8]}"

            db.add(
                Challenge(
                    id=candidate_id,
                    day_number=row.competition_day,
                    challenge_date=row.competition_date,
                    import_batch_id=batch_id,
                    title=row.title,
                    leetcode_number=0,
                    slug=row.slug,
                    leetcode_url=row.canonical_url,
                    difficulty=row.difficulty,
                    topic=row.topic or "General",
                    estimated_time="25 min",
                    summary=summary_text,
                    hint="Analyze problem constraints and edge cases carefully.",
                    input_format=row.input_format,
                    output_format=row.output_format,
                    examples_json=examples_list,
                    constraints_text=row.constraints_text,
                    supported_languages_json=row.supported_languages or None,
                    starter_code_json=row.starter_code or None,
                    schedule_status="scheduled",
                    internal_notes=row.internal_notes or "",
                    created_by_admin_id=admin.id,
                    updated_by_admin_id=admin.id,
                    created_at=authoritative_utc,
                    updated_at=authoritative_utc,
                )
            )
            created_count += 1
            scheduled_days.append(row.competition_day)

        db.flush()

        total_scheduled_days_in_db = int(
            db.scalar(
                select(func.count(Challenge.id)).where(
                    Challenge.day_number.is_not(None),
                    Challenge.day_number >= 1,
                    Challenge.day_number <= preview.total_competition_days,
                    Challenge.schedule_status.in_(("scheduled", "draft")),
                )
            )
            or 0
        )
        remaining_empty_slots = max(
            0, preview.total_competition_days - total_scheduled_days_in_db
        )
        imported_total = created_count + replaced_count

        if imported_total > 0 or pooled_count > 0:
            summary_message = (
                f"Assigned {imported_total} problem(s) to schedule, queued {pooled_count} to Problem Pool. "
                f"{remaining_empty_slots} competition day(s) remain missing/unassigned."
            )
        else:
            summary_message = (
                f"No new challenges scheduled (skipped {skipped_conflicts_count} conflict(s), {skipped_invalid_count} invalid). "
                f"{remaining_empty_slots} competition day(s) remain missing/unassigned."
            )

        db.add(
            ExcelImportBatch(
                id=batch_id,
                filename=preview.filename,
                admin_id=admin.id,
                admin_name=admin.name,
                total_non_empty_rows=preview.total_non_empty_rows,
                valid_rows_count=preview.valid_problems_detected,
                assigned_count=imported_total,
                pooled_count=pooled_count,
                replaced_count=replaced_count,
                skipped_conflicts_count=skipped_conflicts_count,
                skipped_invalid_count=skipped_invalid_count,
                missing_slots_remaining=remaining_empty_slots,
                summary_message=summary_message,
                created_at=authoritative_utc,
            )
        )
        db.add(
            AuditLog(
                admin_id=admin.id,
                admin_name=admin.name,
                admin_role=_role_label(admin.role),
                action="CHALLENGES_BULK_IMPORTED",
                module="Problem Management",
                affected_record=f"{imported_total} scheduled, {pooled_count} pooled from {preview.filename}",
                description=(
                    f"{admin.name} imported Excel '{preview.filename}' "
                    f"(scheduled={imported_total}, pooled={pooled_count}, skipped_conflicts={skipped_conflicts_count}, "
                    f"skipped_invalid={skipped_invalid_count}, missing_slots={remaining_empty_slots})."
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
        batch_id=batch_id,
        imported_count=imported_total,
        created_count=created_count,
        pooled_count=pooled_count,
        replaced_count=replaced_count,
        skipped_conflicts_count=skipped_conflicts_count,
        skipped_invalid_count=skipped_invalid_count,
        extra_problems_skipped=pooled_count,
        remaining_empty_slots=remaining_empty_slots,
        total_competition_days=preview.total_competition_days,
        scheduled_days=scheduled_days,
        summary_message=summary_message,
    )
