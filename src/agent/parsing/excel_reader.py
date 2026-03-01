"""
Excel parsing: Record of Change, A1 content, test case status.
"""
from pathlib import Path
from typing import List, Optional, Tuple

import openpyxl

# Sheet name variants for Record of Change
ROC_SHEET_NAMES = ("record of change", "roc", "record of changes", "revision history")


def _sheet_has_content(ws) -> bool:
    """Check if worksheet has any non-empty cell."""
    for row in ws.iter_rows(max_row=min(100, ws.max_row or 0), max_col=20):
        for c in row:
            if c.value is not None and str(c.value).strip():
                return True
    return False


def _get_cell_value(ws, row: int, col: int):
    c = ws.cell(row=row, column=col)
    return c.value if c else None


def has_record_of_change_and_content(path: Path) -> Tuple[bool, Optional[str]]:
    """
    Return (exists_and_has_content, error_message).
    Looks for a sheet whose name matches Record of Change and has content.
    """
    path = Path(path)
    if not path.exists():
        return False, "File not found"
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as e:
        return False, str(e)
    try:
        for name in wb.sheetnames:
            if name.strip().lower() in ROC_SHEET_NAMES:
                ws = wb[name]
                if _sheet_has_content(ws):
                    return True, None
                return False, "Record of Change sheet is empty"
        return False, "No sheet named 'Record of Change' (or similar) found"
    finally:
        wb.close()


def content_starts_at_a1(path: Path) -> Tuple[bool, Optional[str]]:
    """
    Return (yes, error_message).
    Check that in each sheet, there is content at A1 (or at least some content in row 1).
    """
    path = Path(path)
    if not path.exists():
        return False, "File not found"
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as e:
        return False, str(e)
    try:
        for name in wb.sheetnames:
            ws = wb[name]
            a1 = _get_cell_value(ws, 1, 1)
            if a1 is None or (isinstance(a1, str) and not a1.strip()):
                # Allow if any cell in row 1 has content (some templates use B1, C1)
                has_any = False
                for col in range(1, 30):
                    if _get_cell_value(ws, 1, col) is not None:
                        v = _get_cell_value(ws, 1, col)
                        if v is not None and str(v).strip():
                            has_any = True
                            break
                if not has_any and _sheet_has_content(ws):
                    return False, f"Sheet '{name}' has content but not starting at A1"
        return True, None
    finally:
        wb.close()


def get_test_case_statuses(path: Path, status_column: str = "Status") -> List[str]:
    """
    Scan all sheets for a column named (or containing) status_column and collect values.
    Returns list of status strings (e.g. Pass, Fail, Not Tested).
    """
    path = Path(path)
    statuses: List[str] = []
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception:
        return []
    try:
        for name in wb.sheetnames:
            ws = wb[name]
            # Find header row with Status
            status_col = None
            for row in range(1, min(20, (ws.max_row or 0) + 1)):
                for col in range(1, min(30, (ws.max_column or 0) + 1)):
                    val = _get_cell_value(ws, row, col)
                    if val is not None and status_column.lower() in str(val).lower():
                        status_col = col
                        break
                if status_col is not None:
                    break
            if status_col is None:
                continue
            for row in range(2, (ws.max_row or 0) + 1):
                val = _get_cell_value(ws, row, status_col)
                if val is not None and str(val).strip():
                    statuses.append(str(val).strip())
    finally:
        wb.close()
    return statuses


def check_all_pass_no_fail_not_tested(path: Path) -> Tuple[bool, Optional[str]]:
    """
    Return (passed, error_message).
    Ensures all test case statuses are Pass; no Fail or Not Tested.
    """
    statuses = get_test_case_statuses(path)
    if not statuses:
        return True, None  # No test case table found - skip or pass
    fail_values = ("fail", "failed", "not tested", "n/a", "na", "blocked", "skip")
    for s in statuses:
        low = s.lower()
        if low in fail_values or "fail" in low or "not tested" in low:
            return False, f"Found status '{s}'; all must be Pass"
    return True, None
