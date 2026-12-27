"""Load employee information from the test JSON or staff workbook."""

import json
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook


BASE_DIR = Path(__file__).resolve().parent.parent
TEST_JSON_PATH = BASE_DIR / "tests" / "test_employee_info.json"
STAFF_INFO_PATH = BASE_DIR / "config" / "staff_information.xlsx"


def _iso_date(value):
    """Convert the known input date formats to YYYY-MM-DD."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    value = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"Unrecognised date: {value!r}")


def load_employee_data(test_data=True):
    """Load employee data from the test JSON or staff information workbook."""
    if test_data:
        with TEST_JSON_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)

        employees = []
        for employee in data["employees"]:
            employment = employee["employment"]
            rate_info = employee["rate"]
            holiday_info = employee.get("holiday", {})

            rates = []
            if rate_info.get("initial") is not None:
                rates.append({
                    "date": _iso_date(employment["start"]),
                    "rate": rate_info["initial"],
                })
            rates.extend({
                "date": _iso_date(change["date"]),
                "rate": change["rate"],
            } for change in rate_info.get("changes", []))

            holidays = [{
                "date": _iso_date(entry["date"]),
                "hours": entry["hours"],
            } for entry in holiday_info.get("entries", [])]

            employees.append({
                "name": employee["name"],
                "start_date": _iso_date(employment["start"]),
                "end_date": _iso_date(employment.get("end")),
                "contracted_weekly_hours": employment.get("contracted_weekly_hours"),
                "carry_over_hours": 0,
                "rate_changes": sorted(rates, key=lambda item: item["date"]),
                "holiday_entries": sorted(holidays, key=lambda item: item["date"]),
            })
        return employees

    workbook = load_workbook(STAFF_INFO_PATH, data_only=True, read_only=True)
    try:
        sheet = workbook["Employee Information"]
        rows = sheet.iter_rows(values_only=True)
        headers = next(rows)
        column = {name: index for index, name in enumerate(headers) if name}

        employees = []
        for row in rows:
            name = row[column["Employee"]]
            if not name:
                continue

            weekly_hours = row[column["Weekly Hours"]]
            if weekly_hours is not None and weekly_hours <= 0:
                weekly_hours = None

            rates = []
            for date_column, rate_column in (
                ("R1 Date", "R1 Rate"),
                ("R2 Date", "R2 Rate"),
                ("R3 Date", "R3 Rate"),
            ):
                rate_date = row[column[date_column]]
                rate = row[column[rate_column]]
                if rate_date is not None and rate is not None:
                    rates.append({"date": _iso_date(rate_date), "rate": rate})

            # Leave Date is optional: a blank cell means the employee
            # is still employed. Keep the existing end_date key because
            # the YTD engine already consumes it.
            leave_date = (
                row[column["Leave Date"]]
                if "Leave Date" in column
                else None
            )

            employees.append({
                "name": name,
                "start_date": _iso_date(row[column["Join Date"]]),
                "end_date": _iso_date(leave_date),
                "contracted_weekly_hours": weekly_hours,
                "carry_over_hours": row[column["Carry Over"]] or 0,
                "rate_changes": sorted(rates, key=lambda item: item["date"]),
                "holiday_entries": [],
            })
        return employees
    finally:
        workbook.close()


if __name__ == "__main__":
    for test_data in (True, False):
        employees = load_employee_data(test_data=test_data)
        source = "test JSON" if test_data else "staff workbook"
        print(f"{source}: loaded {len(employees)} employees")
        print("First employee:", employees[0])
