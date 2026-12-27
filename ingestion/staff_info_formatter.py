
import pandas
from pathlib import Path
from openpyxl import load_workbook

from config.settings import FILE_PATH as file_path


def load_staff_info(file_path) -> pandas.DataFrame:
    """
    Load staff information from an Excel file and return it as a DataFrame.
    """
    return pandas.read_excel(file_path)


def regulate_columns(df: pandas.DataFrame) -> pandas.DataFrame:
    """
    Strip unwanted columns and reorder the remaining columns.
    """

    desired_state = [
        'Employee',
        'Total Hours',
        'Total Hourly Pay',
        'Hourly (R1) Rate',
        'Hourly (R1) Hours',
        'Hourly (R1) Pay',
        'Holiday (R1) Rate',
        'Holiday (R1) Hours',
        'Holiday (R1) Pay',
        'Hourly (R2) Rate',
        'Hourly (R2) Hours',
        'Hourly (R2) Pay',
        'Total Payments'
    ]

    return df[desired_state]


def read_payroll_file(file_path):
    """
    Read a payroll report from either CSV or XLSX.
    """

    file_path = Path(file_path)
    extension = file_path.suffix.lower()

    if extension == ".csv":
        return pandas.read_csv(
            file_path,
            skiprows=5,
            skipfooter=32,
            engine="python",
            encoding="cp1252",
            encoding_errors="replace"
        )

    elif extension == ".xlsx":
        return pandas.read_excel(
            file_path,
            skiprows=5,
            skipfooter=32,
            engine="openpyxl",
            sheet_name=0
        )

    else:
        raise ValueError(
            f"Unsupported file format: {file_path.suffix}"
        )


def read_payroll_month(file_path):
    """
    Extract the payroll month from the third line of a CSV
    or the third row of an XLSX workbook.
    """

    file_path = Path(file_path)
    extension = file_path.suffix.lower()

    if extension == ".csv":
        with open(
            file_path,
            "r",
            encoding="cp1252",
            errors="replace"
        ) as file:
            lines = file.readlines()

        return lines[2].strip()

    elif extension == ".xlsx":
        workbook = load_workbook(
            file_path,
            read_only=True,
            data_only=True
        )

        try:
            worksheet = workbook.worksheets[0]
            payroll_month = worksheet.cell(
                row=3,
                column=1
            ).value

            return str(payroll_month).strip()

        finally:
            workbook.close()

    else:
        raise ValueError(
            f"Unsupported file format: {file_path.suffix}"
        )


def load_monthly_records(HOUR_FILE, PAY_FILE):
    """
    Load monthly payroll records from CSV or XLSX files
    and return the formatted DataFrame and payroll month.
    """

    hourly_df = read_payroll_file(HOUR_FILE)
    hourly_df.columns = hourly_df.columns.str.strip()

    pay_df = read_payroll_file(PAY_FILE)
    pay_df.columns = pay_df.columns.str.strip()

    merged_df = pandas.merge(
        hourly_df,
        pay_df,
        on='Employee'
    )

    payroll_month = read_payroll_month(HOUR_FILE)

    return [
        regulate_columns(merged_df),
        payroll_month
    ]
