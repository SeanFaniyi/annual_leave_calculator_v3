
from datetime import date

from PyQt6.QtWidgets import (
    QFrame,
    QVBoxLayout,
    QFileDialog,
    QMessageBox,
)

from config import settings
from ingestion.calculate_metrics import calculate_employee_ytd_results
from ui.pages.log_panel import LogPanel
from ui.signals import log_msg_bus
from .exporter import export_ytd_workbooks
from .period_panel import PeriodPanel
from .preview_panel import PreviewPanel
from ..new_entry.status_bar import StatusBar


class YearToDatePage(QFrame):

    def __init__(self):
        super().__init__()

        # Retain the exact results and period used for the latest calculation.
        self.employee_results = None
        self.excluded_employee_log = None
        self.selected_financial_year_start_year = None
        self.selected_cutoff_date = None
        self.debug_mode = settings.DEBUG_MODE

        self.setup_ui()

    def setup_ui(self):
        self.layout = QVBoxLayout(self)

        self.period_panel = PeriodPanel()
        self.preview_panel = PreviewPanel()
        self.log_panel = LogPanel()

        # The table needs the full width, so the log sits underneath it.
        self.bottom_layout = QVBoxLayout()
        self.bottom_layout.addWidget(self.preview_panel, 3)
        self.bottom_layout.addWidget(self.log_panel, 1)

        self.status_bar = StatusBar()

        self.layout.addWidget(self.period_panel)
        self.layout.addLayout(self.bottom_layout, 1)
        self.layout.addWidget(self.status_bar)

        self.period_panel.calculate_button.clicked.connect(self.calculate_ytd)
        self.period_panel.export_button.clicked.connect(self.export_ytd)

    def calculate_ytd(self):
        """Run the YTD calculation using the period selected in the GUI."""
        self.period_panel.calculate_button.setEnabled(False)
        self.period_panel.export_button.setEnabled(False)

        self.preview_panel.ytd_table.setRowCount(0)

        # Invalidate previous results before starting a new calculation.
        self.employee_results = None
        self.excluded_employee_log = None
        self.selected_financial_year_start_year = None
        self.selected_cutoff_date = None

        try:
            financial_year_start_year, payroll_cutoff_date = (
                self.period_panel.get_selected_period()
            )

            self.debug_mode = settings.DEBUG_MODE
            data_source = "test data" if self.debug_mode else "live data"

            log_msg_bus.info(
                f"Starting YTD calculation for {financial_year_start_year}/"
                f"{financial_year_start_year + 1}, up to "
                f"{payroll_cutoff_date.isoformat()}, using {data_source}."
            )

            employee_results, excluded_employee_log = calculate_employee_ytd_results(
                financial_year_start_year=financial_year_start_year,
                payroll_cutoff_date=payroll_cutoff_date,
            )

            # Retain the exact results used in the preview. Export never recalculates.
            self.employee_results = employee_results
            self.excluded_employee_log = excluded_employee_log
            self.selected_financial_year_start_year = financial_year_start_year
            self.selected_cutoff_date = payroll_cutoff_date

            self.preview_panel.display_results(self.employee_results)

            log_msg_bus.success(
                f"Calculation complete: {len(self.employee_results)} employees included."
            )

            self.log_last_payroll()

            if self.excluded_employee_log:
                log_msg_bus.warning(
                    f"{len(self.excluded_employee_log)} employee(s) excluded from the results:"
                )
                for excluded in self.excluded_employee_log:
                    end_date = excluded["end_date"] or "ongoing"
                    log_msg_bus.warning(
                        f'{excluded["name"]}: {excluded["reason"]} '
                        f'({excluded["start_date"]} to {end_date})'
                    )

            self.period_panel.export_button.setEnabled(True)
            self.period_panel.export_button.setToolTip(
                "Export the displayed calculation to Excel."
            )

        except Exception as error:
            self.employee_results = None
            self.excluded_employee_log = None
            self.selected_financial_year_start_year = None
            self.selected_cutoff_date = None

            log_msg_bus.critical(f"YTD calculation failed: {error}")

        finally:
            self.period_panel.calculate_button.setEnabled(True)

    def log_last_payroll(self):
        """Say how up to date the figures are."""
        if not self.employee_results:
            return

        last_payroll = self.employee_results[0]["last_payroll_date"]

        if last_payroll:
            log_msg_bus.info(f"Includes payrolls up to {last_payroll}.")
        else:
            log_msg_bus.warning(
                "No payrolls are loaded for this financial year yet, "
                "so nobody has accrued any leave."
            )

    def export_ytd(self):
        """Export the latest successful calculation without running it again."""
        if (
            self.employee_results is None
            or self.excluded_employee_log is None
            or self.selected_financial_year_start_year is None
            or self.selected_cutoff_date is None
        ):
            QMessageBox.warning(
                self,
                "Nothing to export",
                "Run a successful YTD calculation before exporting.",
            )
            return

        output_directory = QFileDialog.getExistingDirectory(
            self,
            "Choose a folder for the Excel exports",
        )
        if not output_directory:
            return

        try:
            output_path = export_ytd_workbooks(
                employee_results=self.employee_results,
                excluded_employee_log=self.excluded_employee_log,
                output_directory=output_directory,
                financial_year_start_year=self.selected_financial_year_start_year,
                cutoff_date=self.selected_cutoff_date,
                debug_mode=self.debug_mode,
            )

            log_msg_bus.success(f"Excel exports saved to {output_directory}")
            QMessageBox.information(
                self,
                "Export complete",
                "The Excel workbook has been created with four worksheets:\n\n"
                "This Year — estimates and actual leave\n"
                "Estimates — to share with staff in April\n"
                "Excluded Employees — to work out by hand\n"
                "How It Works — what each column means\n\n"
                f"File: {output_path.name}\n"
                f"Location: {output_directory}",
            )

        except Exception as error:
            log_msg_bus.critical(f"Excel export failed: {error}")
            QMessageBox.critical(
                self,
                "Export failed",
                f"The Excel files could not be created:\n\n{error}",
            )
