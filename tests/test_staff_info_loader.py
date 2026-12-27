import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook

from ingestion import staff_info_loader


class TestStaffInfoLoader(unittest.TestCase):

    def create_staff_workbook(self, path):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Employee Information"
        sheet.append([
            "Employee",
            "Join Date",
            "Leave Date",
            "Weekly Hours",
            "Carry Over",
            "R1 Date",
            "R1 Rate",
            "R2 Date",
            "R2 Rate",
            "R3 Date",
            "R3 Rate",
        ])
        sheet.append([
            "Former Employee",
            "2020-01-01",
            "2024-06-15",
            37.5,
            0,
            "2020-01-01",
            12.0,
            None,
            None,
            None,
            None,
        ])
        sheet.append([
            "Current Employee",
            "2022-03-01",
            None,
            20,
            0,
            "2022-03-01",
            11.0,
            None,
            None,
            None,
            None,
        ])
        workbook.save(path)
        workbook.close()

    def test_workbook_leave_dates_are_loaded(self):
        """\n\nA populated Leave Date is returned as end_date in ISO format."""
        with tempfile.TemporaryDirectory() as temp_dir:
            workbook_path = Path(temp_dir) / "staff.xlsx"
            self.create_staff_workbook(workbook_path)

            with patch.object(
                staff_info_loader,
                "STAFF_INFO_PATH",
                workbook_path,
            ):
                employees = staff_info_loader.load_employee_data(
                    test_data=False
                )

        former = next(
            employee for employee in employees
            if employee["name"] == "Former Employee"
        )
        self.assertEqual(former["end_date"], "2024-06-15")

    def test_blank_leave_date_is_loaded_as_none(self):
        """\n\nA blank Leave Date remains None for a current employee."""
        with tempfile.TemporaryDirectory() as temp_dir:
            workbook_path = Path(temp_dir) / "staff.xlsx"
            self.create_staff_workbook(workbook_path)

            with patch.object(
                staff_info_loader,
                "STAFF_INFO_PATH",
                workbook_path,
            ):
                employees = staff_info_loader.load_employee_data(
                    test_data=False
                )

        current = next(
            employee for employee in employees
            if employee["name"] == "Current Employee"
        )

        self.assertIsNone(current["end_date"])


if __name__ == "__main__":
    unittest.main()