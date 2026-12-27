# tests/generate_test_year.py

from pathlib import Path

import pandas

from openpyxl import load_workbook

BASE_DIR = Path(__file__).parent

MASTER_DATASET = (BASE_DIR / "master_dataset.xlsx")

HOURLY_TEMPLATE = (BASE_DIR/ "blank_hour.xlsx")

PAY_TEMPLATE = (BASE_DIR/ "blank_pay.xlsx")

OUTPUT_DIR = (BASE_DIR/ "generated")

def calculate_pay_values(effective_hours, holiday_hours, expected_rate):
    if pandas.isna(expected_rate):
        expected_rate = 12.21

    normal_pay = round(effective_hours * expected_rate, 2)
    holiday_pay = round(holiday_hours* expected_rate,2)
    total_payments = round(normal_pay+ holiday_pay,2)

    return (
        normal_pay,
        holiday_pay,
        total_payments
    )

def build_hourly_row(record):


    employee = record["Employee"]

    effective_hours = float(record["Effective Hours"])

    holiday_hours = float(record["Holiday Hours"])

    expected_rate = record["Expected Rate"]

    payroll_hours = float(record["Payroll Hours Override"])

    normal_pay, holiday_pay, _ = (
        calculate_pay_values(effective_hours,holiday_hours,expected_rate))

    return [
        employee,
        payroll_hours,
        normal_pay,
        expected_rate,
        payroll_hours,
        normal_pay,
        expected_rate,
        holiday_hours,
        holiday_pay,
        "",
        "",
        ""
    ]


def build_pay_row(record):


    _, _, total_payments = (
        calculate_pay_values(
            float(record["Effective Hours"]),

            float(record["Holiday Hours"]),

            record["Expected Rate"]
        )
    )

    return [record["Employee"],total_payments]


def find_total_row(ws):

    for row in range(1,ws.max_row + 1):

        value = ws.cell(row=row,column=1).value
        if (isinstance(value,str) and value.strip().lower() == "total"):
            return row

    return 7


def generate_hour_file(payroll_month,records):

    wb = load_workbook(HOURLY_TEMPLATE)

    ws = wb.active

    total_row = find_total_row(ws)

    for record in records:
        ws.insert_rows(total_row)

        values = (build_hourly_row(record))

        for col_num, value in enumerate(values,start=1):
            ws.cell(row=total_row,column=col_num).value = value

        total_row += 1

    output_file = (OUTPUT_DIR/ f"{payroll_month}_hour.xlsx")

    wb.save(output_file)

    print(f"Created: "f"{output_file.name}")


def generate_pay_file(payroll_month,records):
    wb = load_workbook(PAY_TEMPLATE)

    ws = wb.active

    total_row = find_total_row(ws)

    for record in records:
        ws.insert_rows(total_row)
        values = (build_pay_row(record))

        for col_num, value in enumerate(values,start=1):
            ws.cell(row=total_row,column=col_num).value = value
        total_row += 1

    output_file = (OUTPUT_DIR/ f"{payroll_month}_pay.xlsx")

    wb.save(output_file)

    print(f"Created:{output_file.name}")


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    for file in OUTPUT_DIR.glob("*"):
        file.unlink()

    dataframe = (pandas.read_excel(MASTER_DATASET))

    grouped = dataframe.groupby("Payroll Month")

    print("\nGenerating files...\n")

    for (payroll_month,group) in grouped:
        records = (group.to_dict(orient="records"))

        generate_hour_file(payroll_month,records)

        generate_pay_file(payroll_month,records)

    convert_generated_xlsx_to_csv()

    print("\nFinished.")

    print(f"\nOutput Folder:\n{OUTPUT_DIR}")


def convert_generated_xlsx_to_csv():

    print("\nConverting XLSX -> CSV\n")

    for xlsx_file in OUTPUT_DIR.glob("*.xlsx"):
        csv_file = (xlsx_file.parent/ f"{xlsx_file.stem}.csv")

        workbook = load_workbook(xlsx_file,data_only=True)

        worksheet = workbook.active

        rows = []

        for row in worksheet.iter_rows(values_only=True):
            rows.append(row)

        dataframe = pandas.DataFrame(rows)

        dataframe.to_csv(csv_file,index=False,header=False)

        print(f"Converted: {csv_file.name}")


if __name__ == "__main__":
    main()
