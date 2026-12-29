
import pandas
from pathlib import Path
from openpyxl import load_workbook

from config.settings import FILE_PATH as file_path
from ui.signals import log_msg_bus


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
    Read the employee rows of a payroll report from either CSV or XLSX.

    Employees end at the "Total" row, however long the section below it is.
    """

    file_path = Path(file_path)
    extension = file_path.suffix.lower()

    if extension == ".csv":
        def read(**options):
            return pandas.read_csv(
                file_path,
                skiprows=5,
                engine="python",
                encoding="cp1252",
                encoding_errors="replace",
                **options
            )

    elif extension == ".xlsx":
        def read(**options):
            return pandas.read_excel(
                file_path,
                skiprows=5,
                engine="openpyxl",
                sheet_name=0,
                **options
            )

    else:
        raise ValueError(
            f"Unsupported file format: {file_path.suffix}"
        )

    first_column = read(usecols=[0]).iloc[:, 0].astype(str)
    is_total = first_column.str.strip().str.lower() == "total"

    if not is_total.any():
        raise ValueError(
            f"No 'Total' row found in {file_path.name}, so the end of the "
            "employee list is unknown. Nothing was imported."
        )

    return read(nrows=int(is_total.to_numpy().argmax()))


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

        return lines[2].split(",")[0].strip().strip('"')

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


def warn_about_unmatched_names(hourly_df, pay_df):
    """
    Warn about names the import will drop or mix up.

    Only employees in both files are imported, and each name must be unique.
    """

    def names(df):
        cleaned = df["Employee"].dropna().astype(str).str.strip()
        return cleaned[~cleaned.str.lower().isin(["", "total"])]

    hourly_names = names(hourly_df)
    pay_names = names(pay_df)

    for index, name in pay_names.items():
        if name not in set(hourly_names):
            log_msg_bus.critical(
                f"{name}: paid £{pay_df.loc[index, 'Total Payments']} but "
                "missing from the hourly file. NOT imported."
            )

    for name in hourly_names:
        if name not in set(pay_names):
            log_msg_bus.critical(
                f"{name}: in the hourly file but missing from the main "
                "file. NOT imported."
            )

    duplicates = (
        set(hourly_names[hourly_names.duplicated()])
        | set(pay_names[pay_names.duplicated()])
    )

    for name in sorted(duplicates):
        log_msg_bus.critical(
            f"{name}: appears more than once on payroll. Do not stage this "
            "month: they would save as one person with 0 hours."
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

    warn_about_unmatched_names(hourly_df, pay_df)

    # Stray spaces must not stop the two files matching.
    for df in (hourly_df, pay_df):
        df["Employee"] = df["Employee"].map(
            lambda name: name.strip() if isinstance(name, str) else name
        )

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
