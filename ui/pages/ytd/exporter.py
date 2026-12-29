"""Excel export for the Calculate YTD page."""

from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from config import settings
from ingestion.calculate_metrics import (
    ANNUAL_HOLIDAY_WEEKS,
    BOOK_AHEAD_SHARE,
    HOLIDAY_ACCRUAL_RATE,
)


PURPLE = "5D2BA8"
LIGHT_PURPLE = "8E6CC9"
DARK_PURPLE = "3F176F"
WHITE = "FFFFFF"
GREY_TEXT = "444444"
BORDER_GREY = "D9D9D9"
LEAVER_FILL = "E7E6E6"

HOURS = "0.0;[Red]-0.0;0.0"
DATE = "dd mmm yyyy"
BLANK = "-"

# (heading, width)
YTD_COLUMNS = [
    ("Employee", 24),
    ("Start Date", 13),
    ("Leave Date", 13),
    ("Contracted Weekly Hours", 13),
    ("Contracted Minimum Leave (hrs)", 15),
    ("Based On", 16),
    ("Hours Worked (12 months)", 13),
    ("Average Weekly Hours", 12),
    ("Estimated Leave (hrs)", 12),
    ("80% Of Estimated Leave (hrs)", 14),
    ("Hours Worked So Far", 13),
    ("Average Weekly Hours", 12),
    ("Leave Accrued (hrs)", 12),
    ("Leave Taken (hrs)", 12),
    ("Accrued Remaining (hrs)", 13),
    ("Carry-over (hrs)", 13),
]

ESTIMATE_COLUMNS = [
    ("Employee", 24),
    ("Start Date", 14),
    ("Based On", 18),
    ("Hours Worked (12 months)", 16),
    ("Holiday Taken (hrs)", 14),
    ("Average Weekly Hours", 14),
    ("Estimated Leave (hrs)", 14),
    ("80% Of Estimated Leave (hrs)", 16),
]

EXCLUDED_COLUMNS = [
    ("Employee", 24),
    ("Exclusion Reason", 40),
    ("Start Date", 16),
    ("End Date", 16),
]


def _font(**options):
    return Font(name="Arial", **{"size": 10, **options})


def _blank_if_none(value):
    return BLANK if value is None else value


def _parse_date(value):
    return date.fromisoformat(value) if value else None


def _fit_to_page_width(ws):
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def _build_sheet(ws, title, details, columns, headers_row):
    """Add the title, the detail lines and the heading row."""
    ws["A1"] = title
    ws["A1"].font = _font(size=16, bold=True, color=PURPLE)
    ws.row_dimensions[1].height = 26

    for row, text in enumerate(details, start=2):
        ws.cell(row, 1, text).font = _font(color=GREY_TEXT)

    for column, (heading, width) in enumerate(columns, start=1):
        cell = ws.cell(headers_row, column, heading)
        cell.font = _font(bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=PURPLE)
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        ws.column_dimensions[get_column_letter(column)].width = width

    ws.row_dimensions[headers_row].height = 44
    ws.freeze_panes = ws.cell(headers_row + 1, 2)
    ws.sheet_view.showGridLines = False

    _fit_to_page_width(ws)


def _write_row(ws, row, values, left=(1,), bold=(), dividers=(), fill=None):
    """Write one employee row."""
    for column, value in enumerate(values, start=1):
        cell = ws.cell(row, column, value)
        cell.font = _font(bold=column in bold)
        cell.number_format = DATE if isinstance(value, date) else HOURS
        cell.alignment = Alignment(
            horizontal="left" if column in left else "right",
            vertical="center",
        )
        cell.border = Border(
            bottom=Side(style="thin", color=BORDER_GREY),
            left=(
                Side(style="medium", color=PURPLE)
                if column in dividers
                else None
            ),
        )
        if fill:
            cell.fill = PatternFill("solid", fgColor=fill)

    ws.row_dimensions[row].height = 21


def _finish_sheet(ws, headers_row, column_count, row_count, empty_message):
    if not row_count:
        ws.cell(headers_row + 1, 1, empty_message).font = _font()

    last_column = get_column_letter(column_count)
    last_row = headers_row + max(row_count, 1)
    ws.auto_filter.ref = f"A{headers_row}:{last_column}{last_row}"


def ytd_row_values(employee):
    """Return one employee's figures in YTD_COLUMNS order.

    The page and the export both use this, so they always match.
    """
    estimate = employee["estimate"] or {}

    return [
        employee["name"],
        _parse_date(employee["start_date"]),
        _parse_date(employee["date_left"]),
        _blank_if_none(employee["contracted_weekly_hours"]),
        _blank_if_none(employee["contracted_minimum_leave_hours"]),
        estimate.get("basis", BLANK),
        estimate.get("hours_worked", BLANK),
        estimate.get("average_weekly_hours", BLANK),
        estimate.get("leave_hours", BLANK),
        estimate.get("book_ahead_hours", BLANK),
        employee["hours_worked"],
        employee["average_weekly_hours"],
        employee["leave_accrued_hours"],
        employee["leave_taken_hours"],
        employee["accrued_remaining_hours"],
        employee["carry_over_hours"],
    ]


def _add_ytd_sheet(ws, employee_results, details):
    headers_row = 8

    _build_sheet(
        ws,
        "Annual Leave: This Year",
        details + [
            "Estimate = based on the last full year of hours. Only shown for "
            "staff with 1+ year. Actual = 12.07% of hours worked this year. "
            "Allocate leave from the actual figures.",
        ],
        YTD_COLUMNS,
        headers_row,
    )

    for first, last, text, colour in (
        (6, 10, "ESTIMATE (planning only)", LIGHT_PURPLE),
        (11, 16, "ACTUAL (this year)", DARK_PURPLE),
    ):
        ws.merge_cells(
            start_row=7, end_row=7, start_column=first, end_column=last
        )
        cell = ws.cell(7, first, text)
        cell.font = _font(bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=colour)
        cell.alignment = Alignment(horizontal="center", vertical="center")

    ws.row_dimensions[7].height = 20

    for row, employee in enumerate(employee_results, start=headers_row + 1):
        _write_row(
            ws,
            row,
            ytd_row_values(employee),
            bold=(9, 13, 15),
            dividers=(6, 11),
            fill=LEAVER_FILL if employee["has_left"] else None,
        )

    _finish_sheet(
        ws,
        headers_row,
        len(YTD_COLUMNS),
        len(employee_results),
        "No included employees for this calculation.",
    )


def _add_estimates_sheet(ws, employee_results, details):
    headers_row = 7

    _build_sheet(
        ws,
        "Annual Leave: Estimates (planning only)",
        details + [
            "Tell staff: this is only an estimate, based on your past hours. "
            "Your actual leave builds up at 12.07% of the hours you work, "
            "and may be higher or lower.",
        ],
        ESTIMATE_COLUMNS,
        headers_row,
    )

    # Leavers do not need an estimate for the year ahead.
    employees = [item for item in employee_results if not item["has_left"]]

    for row, employee in enumerate(employees, start=headers_row + 1):
        estimate = employee["estimate"] or {}
        _write_row(
            ws,
            row,
            [
                employee["name"],
                _parse_date(employee["start_date"]),
                estimate.get("basis", BLANK),
                estimate.get("hours_worked", BLANK),
                estimate.get("holiday_taken_hours", BLANK),
                estimate.get("average_weekly_hours", BLANK),
                estimate.get("leave_hours", BLANK),
                estimate.get("book_ahead_hours", BLANK),
            ],
            bold=(7, 8),
        )

    _finish_sheet(
        ws,
        headers_row,
        len(ESTIMATE_COLUMNS),
        len(employees),
        "No included employees for this calculation.",
    )


def _add_excluded_sheet(ws, excluded_employee_log, details):
    headers_row = 7

    _build_sheet(
        ws,
        "Annual Leave: Excluded Employees",
        details + [
            "Special cases that fall in this financial year. "
            "Work these out by hand.",
        ],
        EXCLUDED_COLUMNS,
        headers_row,
    )

    for row, excluded in enumerate(
        excluded_employee_log, start=headers_row + 1
    ):
        _write_row(
            ws,
            row,
            [
                excluded["name"],
                excluded["reason"],
                _parse_date(excluded["start_date"]),
                _parse_date(excluded["end_date"]) or "Ongoing",
            ],
            left=(1, 2),
        )

    _finish_sheet(
        ws,
        headers_row,
        len(EXCLUDED_COLUMNS),
        len(excluded_employee_log),
        "No employees were excluded.",
    )


def _add_how_it_works_sheet(ws):
    if settings.ROUND_LEAVE_EACH_PAYROLL:
        rounding = (
            "Leave is rounded to the nearest hour on each payroll, "
            "then added up."
        )
    else:
        rounding = (
            "Leave is added up exactly, then rounded up once to the next hour."
        )

    ws["A1"] = "How It Works"
    ws["A1"].font = _font(size=16, bold=True, color=PURPLE)
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 110
    ws.sheet_view.showGridLines = False
    _fit_to_page_width(ws)

    for row, (label, text) in enumerate((
        ("Leave Accrued", f"{HOLIDAY_ACCRUAL_RATE:.2%} of the hours worked "
         "this financial year. This is the real figure."),
        ("Rounding", rounding),
        ("Accrued Remaining", "Leave Accrued minus Leave Taken. "
         "Carry-over is separate and is not included."),
        ("Leave Taken", "Holiday pay divided by hourly rate."),
        ("Estimated Leave", "The same sum on a past full year of hours. "
         "For planning only."),
        ("Based On", "Full fin year = employed for all of the last financial "
         "year. Past 12 months = 1+ year of service, using the last 12 "
         "payrolls. A dash means under 1 year, or not enough payrolls "
         "loaded."),
        ("80% Of Estimated Leave", f"Guide only: staff with 1+ year can "
         f"usually book up to {BOOK_AHEAD_SHARE:.0%} of their estimate, "
         "case by case."),
        ("Contracted Minimum Leave", f"Contracted weekly hours x "
         f"{ANNUAL_HOLIDAY_WEEKS} for the full year, reduced for anyone who "
         "joined or left during it. At the end of the year, or when they "
         "leave, fixed-hours staff get this or Leave Accrued, whichever is "
         "higher."),
        ("Average Weekly Hours", "Counts paid holiday as well as hours "
         "worked."),
        ("Grey rows", "Employees who have left."),
    ), start=3):
        ws.cell(row, 1, label).font = _font(bold=True)
        ws.cell(row, 2, text).font = _font()
        for column in (1, 2):
            ws.cell(row, column).alignment = Alignment(
                vertical="top", wrap_text=True
            )
        ws.row_dimensions[row].height = 42 if len(text) > 200 else (
            30 if len(text) > 115 else 18
        )


def export_ytd_workbooks(
    employee_results,
    excluded_employee_log,
    output_directory,
    financial_year_start_year,
    cutoff_date,
    debug_mode,
):
    """Export one workbook: This Year, Estimates, Excluded, How It Works."""

    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)

    last_payroll = _parse_date(
        employee_results[0]["last_payroll_date"] if employee_results else None
    )

    details = [
        f"Financial year: {financial_year_start_year}/"
        f"{financial_year_start_year + 1}",
        f"Calculated to: {cutoff_date:%d %B %Y}. Last payroll loaded: "
        + (f"{last_payroll:%d %B %Y}" if last_payroll else "none this year"),
        f"Data source: "
        f"{'TEST DATA' if debug_mode else 'LIVE PAYROLL DATA'}. "
        f"Generated: {datetime.now():%d %B %Y at %H:%M}",
    ]

    workbook = Workbook()
    this_year = workbook.active
    this_year.title = "This Year"

    _add_ytd_sheet(this_year, employee_results, details)
    _add_estimates_sheet(
        workbook.create_sheet("Estimates"), employee_results, details
    )
    _add_excluded_sheet(
        workbook.create_sheet("Excluded Employees"),
        excluded_employee_log,
        details,
    )
    _add_how_it_works_sheet(workbook.create_sheet("How It Works"))

    output_path = output_directory / "Annual_Leave_YTD.xlsx"
    workbook.save(output_path)

    return output_path
