
"""Excel exports for the Year To Date annual leave page."""

from datetime import datetime
from pathlib import Path
import math

from openpyxl import Workbook
from openpyxl.styles import (
    Alignment,
    Border,
    Font,
    PatternFill,
    Side,
)
from openpyxl.utils import get_column_letter


PURPLE = "5D2BA8"
WHITE = "FFFFFF"
ACCRUAL_FILL = "FCE4D6"
BORDER_GREY = "D9D9D9"


def round_up_to_half_hour(value):
    """Match the calculation engine's display rounding."""
    return math.ceil(round(float(value or 0), 8) * 2) / 2


def _hours(value):
    return round_up_to_half_hour(value)


def _style_title(cell):
    cell.font = Font(
        name="Aptos Display",
        size=16,
        bold=True,
        color=PURPLE,
    )


def _style_header_row(ws, row_number, start_col, end_col):
    fill = PatternFill("solid", fgColor=PURPLE)

    for col in range(start_col, end_col + 1):
        cell = ws.cell(row=row_number, column=col)
        cell.fill = fill
        cell.font = Font(bold=True, color=WHITE)
        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )
        cell.border = Border(
            bottom=Side(style="thin", color=BORDER_GREY)
        )

    ws.row_dimensions[row_number].height = 36


def _finish_sheet(
    ws,
    headers_row,
    data_start_row,
    last_col,
    widths,
):
    last_row = max(ws.max_row, data_start_row)

    ws.freeze_panes = f"A{data_start_row}"
    ws.auto_filter.ref = (
        f"A{headers_row}:{get_column_letter(last_col)}{last_row}"
    )

    for col, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col)].width = width

    ws.sheet_view.showGridLines = False

    for row in ws.iter_rows(
        min_row=data_start_row,
        max_row=last_row,
        max_col=last_col,
    ):
        for cell in row:
            cell.alignment = Alignment(vertical="center")


def create_main_workbook(
    employee_results,
    financial_year_start_year,
    cutoff_date,
    debug_mode,
):
    """Create the main YTD worksheet."""

    workbook = Workbook()
    ws = workbook.active
    ws.title = "YTD"

    # Workbook heading and metadata.
    ws.merge_cells("A1:I1")
    ws["A1"] = "Annual Leave — Year To Date"
    _style_title(ws["A1"])

    ws.merge_cells("A2:I2")
    ws["A2"] = (
        f"Financial year: {financial_year_start_year}/"
        f"{financial_year_start_year + 1}"
    )

    ws.merge_cells("A3:I3")
    ws["A3"] = f"Calculated to: {cutoff_date:%d %B %Y}"

    ws.merge_cells("A4:I4")
    ws["A4"] = (
        f"Data source: "
        f"{'TEST DATA' if debug_mode else 'LIVE PAYROLL DATA'}"
    )

    ws.merge_cells("A5:I5")
    ws["A5"] = (
        f"Generated: {datetime.now():%d %B %Y at %H:%M}"
    )

    # Main employee table.
    headers_row = 7

    headers = [
        "Employee",
        "Average Weekly Hours",
        "Contractual Weekly Hours",
        "Annual Entitlement (hrs)",
        "Accrued So Far (hrs)",
        "Holiday Taken (hrs)",
        "Remaining — Full Year (hrs)",
        "Remaining — Current Accrual (hrs)",
        "Calculation Basis",
    ]

    for col, header in enumerate(headers, start=1):
        ws.cell(headers_row, col, header)

    _style_header_row(
        ws,
        headers_row,
        1,
        len(headers),
    )

    data_start_row = headers_row + 1

    for row_number, employee in enumerate(
        employee_results,
        start=data_start_row,
    ):
        annual_entitlement = employee[
            "contractual_yearly_entitlement_hours"
        ]

        accrued = employee["current_fy_accrued_holiday"]
        taken = employee["estimated_holiday_taken_hours"]
        accrual_based = bool(employee["accrual_based"])

        values = [
            employee["name"],
            _hours(employee["effective_average_weekly_hours"]),
            _hours(employee["contracted_weekly_hours"]),
            _hours(annual_entitlement),
            _hours(accrued),
            _hours(taken),
            _hours(annual_entitlement - taken),
            _hours(accrued - taken),
            "12.07% Accrual" if accrual_based else "Snapshot",
        ]

        for col, value in enumerate(values, start=1):
            cell = ws.cell(row_number, col, value)

            if col in range(2, 9):
                cell.number_format = '0.0;[Red]-0.0'

            # Highlight employees calculated using 12.07% accrual.
            if accrual_based:
                cell.fill = PatternFill(
                    "solid",
                    fgColor=ACCRUAL_FILL,
                )

        ws.row_dimensions[row_number].height = 21

    if not employee_results:
        ws.cell(
            data_start_row,
            1,
            "No included employees for this calculation.",
        )

    _finish_sheet(
        ws,
        headers_row,
        data_start_row,
        len(headers),
        [
            30,  # Employee
            20,  # Average weekly hours
            24,  # Contractual weekly hours
            22,  # Annual entitlement
            21,  # Accrued so far
            20,  # Holiday taken
            25,  # Remaining full year
            30,  # Remaining current accrual
            22,  # Calculation basis
        ],
    )

    return workbook


def create_excluded_workbook(
    excluded_employee_log,
    financial_year_start_year,
    cutoff_date,
    debug_mode,
):
    """Create the excluded employees worksheet."""

    workbook = Workbook()
    ws = workbook.active
    ws.title = "Excluded Employees"

    ws.merge_cells("A1:D1")
    ws["A1"] = "Annual Leave — Excluded Employees"
    _style_title(ws["A1"])

    ws.merge_cells("A2:D2")
    ws["A2"] = (
        f"Financial year: {financial_year_start_year}/"
        f"{financial_year_start_year + 1}"
    )

    ws.merge_cells("A3:D3")
    ws["A3"] = f"Calculated to: {cutoff_date:%d %B %Y}"

    ws.merge_cells("A4:D4")
    ws["A4"] = (
        f"Data source: "
        f"{'TEST DATA' if debug_mode else 'LIVE PAYROLL DATA'}"
    )

    ws.merge_cells("A5:D5")
    ws["A5"] = (
        f"Generated: {datetime.now():%d %B %Y at %H:%M}"
    )

    headers_row = 7

    headers = [
        "Employee",
        "Exclusion Reason",
        "Start Date",
        "End Date",
    ]

    for col, header in enumerate(headers, start=1):
        ws.cell(headers_row, col, header)

    _style_header_row(
        ws,
        headers_row,
        1,
        len(headers),
    )

    data_start_row = headers_row + 1

    for row_number, excluded in enumerate(
        excluded_employee_log,
        start=data_start_row,
    ):
        values = [
            excluded.get("name", ""),
            excluded.get("reason", ""),
            excluded.get("start_date", ""),
            excluded.get("end_date") or "Ongoing",
        ]

        for col, value in enumerate(values, start=1):
            ws.cell(row_number, col, value)

        ws.row_dimensions[row_number].height = 21

    if not excluded_employee_log:
        ws.cell(
            data_start_row,
            1,
            "No employees were excluded.",
        )

    _finish_sheet(
        ws,
        headers_row,
        data_start_row,
        len(headers),
        [
            30,
            45,
            18,
            18,
        ],
    )

    return workbook


def export_ytd_workbooks(
    employee_results,
    excluded_employee_log,
    output_directory,
    financial_year_start_year,
    cutoff_date,
    debug_mode,
):
    """
    Export one Excel workbook containing two worksheets:
    1. YTD
    2. Excluded Employees
    """

    output_directory = Path(output_directory)
    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Create the main workbook.
    workbook = create_main_workbook(
        employee_results,
        financial_year_start_year,
        cutoff_date,
        debug_mode,
    )

    # Create the excluded worksheet separately, then copy it
    # into the main workbook.
    excluded_workbook = create_excluded_workbook(
        excluded_employee_log,
        financial_year_start_year,
        cutoff_date,
        debug_mode,
    )

    source = excluded_workbook["Excluded Employees"]
    target = workbook.create_sheet("Excluded Employees")

    for row in source.iter_rows():
        for source_cell in row:
            target_cell = target.cell(
                row=source_cell.row,
                column=source_cell.column,
                value=source_cell.value,
            )

            if source_cell.has_style:
                target_cell._style = source_cell._style

            if source_cell.number_format:
                target_cell.number_format = source_cell.number_format

            if source_cell.hyperlink:
                target_cell._hyperlink = source_cell.hyperlink

            if source_cell.comment:
                target_cell.comment = source_cell.comment

    # Copy column widths and row heights.
    for column, dimension in source.column_dimensions.items():
        target.column_dimensions[column].width = dimension.width

    for row_number, dimension in source.row_dimensions.items():
        target.row_dimensions[row_number].height = dimension.height

    target.freeze_panes = source.freeze_panes
    target.auto_filter.ref = source.auto_filter.ref
    target.sheet_view.showGridLines = False

    # Save a single workbook.
    output_path = output_directory / "Annual_Leave_YTD.xlsx"
    workbook.save(output_path)

    return output_path
