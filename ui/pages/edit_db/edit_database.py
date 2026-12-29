
from datetime import datetime

from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QPushButton,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QHBoxLayout,
    QMessageBox,
    QHeaderView,
    QFileDialog,
)
from PyQt6.QtCore import Qt

from config import settings
from database.backup import backup_database
from database.month_handler import (
    get_database_path,
    get_all_months,
    get_month_records,
    delete_month,
    dump_database_by_month,
)
from ui.pages.log_panel import LogPanel
from ui.signals import log_msg_bus


class EditDatabasePage(QFrame):

    def __init__(self):
        super().__init__()

        self.selected_month_id = None
        self.months = []

        self.setup_ui()
        self.refresh_database()

    def setup_ui(self):

        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)

        # -------------------------------------------------
        # Top button panel
        # -------------------------------------------------

        self.button_panel = QFrame()
        self.button_panel.setObjectName("card")

        self.button_panel.setStyleSheet("""
            QFrame#card {
                background: white;
                border: 1px solid #dddddd;
                border-radius: 15px;
            }

            QPushButton {
                background: #6d31d6;
                color: white;
                border-radius: 8px;
                padding: 10px;
                min-width: 130px;
            }

            QPushButton:hover {
                background: #7b43df;
            }

            QLabel {
                border: none;
            }
        """)

        button_layout = QHBoxLayout(self.button_panel)

        self.refresh_button = QPushButton("Refresh Database")
        self.refresh_button.clicked.connect(self.refresh_database)

        self.dump_button = QPushButton("Dump")
        self.dump_button.clicked.connect(self.dump_database)

        self.database_label = QLabel()
        self.database_label.setStyleSheet(
            "font-weight: bold; color: #5d2ba8;"
        )

        self.month_count_label = QLabel("Months stored: 0")

        button_layout.addWidget(self.refresh_button)
        button_layout.addWidget(self.dump_button)
        button_layout.addStretch()
        button_layout.addWidget(self.database_label)
        button_layout.addSpacing(20)
        button_layout.addWidget(self.month_count_label)

        main_layout.addWidget(self.button_panel)

        # -------------------------------------------------
        # Upper section: month selector and logs
        # -------------------------------------------------

        upper_layout = QHBoxLayout()
        upper_layout.setSpacing(12)

        # Month selection panel
        self.month_panel = QFrame()
        self.month_panel.setObjectName("card")
        self.month_panel.setStyleSheet(self.card_style())

        month_layout = QVBoxLayout(self.month_panel)

        month_title = QLabel("Month Selection")
        month_title.setStyleSheet(self.heading_style())

        self.month_combo = QComboBox()
        self.month_combo.setMinimumHeight(38)
        self.month_combo.currentIndexChanged.connect(
            self.month_selected
        )

        self.month_details = QLabel(
            "Select a payroll month."
        )
        self.month_details.setWordWrap(True)

        self.delete_button = QPushButton("Delete Selected Month")
        self.delete_button.setStyleSheet("""
            QPushButton {
                background: #c0392b;
                color: white;
                border-radius: 8px;
                padding: 10px;
            }

            QPushButton:hover {
                background: #a93226;
            }

            QPushButton:disabled {
                background: #aaaaaa;
            }
        """)
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self.confirm_delete)

        month_layout.addWidget(month_title)
        month_layout.addWidget(self.month_combo)
        month_layout.addWidget(self.month_details)
        month_layout.addStretch()
        month_layout.addWidget(self.delete_button)

        # Logs
        self.log_panel = LogPanel()

        upper_layout.addWidget(self.month_panel, 1)
        upper_layout.addWidget(self.log_panel, 1)

        main_layout.addLayout(upper_layout)

        # -------------------------------------------------
        # Bottom section: full-width table
        # -------------------------------------------------

        self.table_panel = QFrame()
        self.table_panel.setObjectName("card")
        self.table_panel.setStyleSheet(self.card_style())

        table_layout = QVBoxLayout(self.table_panel)

        table_title = QLabel("Payroll Records")
        table_title.setStyleSheet(self.heading_style())

        self.record_count_label = QLabel(
            "Select a month to view its records."
        )

        self.records_table = QTableWidget()

        self.records_table.setColumnCount(6)
        self.records_table.setHorizontalHeaderLabels([
            "Employee",
            "Effective Hours",
            "Holiday Pay",
            "Normal Pay",
            "Expected Rate",
            "Total Payments",
        ])

        self.records_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.records_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.records_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )

        self.records_table.verticalHeader().setVisible(False)

        header = self.records_table.horizontalHeader()
        header.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.Stretch
        )

        for column in range(1, 6):
            header.setSectionResizeMode(
                column,
                QHeaderView.ResizeMode.ResizeToContents
            )

        self.records_table.setAlternatingRowColors(True)

        self.records_table.setStyleSheet("""
            QTableWidget {
                background: white;
                alternate-background-color: #f7f5fb;
                border: 1px solid #dddddd;
                gridline-color: #eeeeee;
                selection-background-color: #e6dcf8;
                selection-color: black;
            }

            QHeaderView::section {
                background: #f3effa;
                color: #5d2ba8;
                font-weight: bold;
                padding: 8px;
                border: none;
                border-bottom: 1px solid #dddddd;
            }
        """)

        table_layout.addWidget(table_title)
        table_layout.addWidget(self.record_count_label)
        table_layout.addWidget(self.records_table)

        main_layout.addWidget(self.table_panel, 1)

    # -----------------------------------------------------
    # Styling
    # -----------------------------------------------------

    @staticmethod
    def card_style():
        return """
            QFrame#card {
                background: white;
                border: 1px solid #dddddd;
                border-radius: 15px;
            }

            QLabel {
                border: none;
            }

            QComboBox {
                padding: 8px;
                border: 1px solid lightgray;
                border-radius: 5px;
                background: white;
            }
        """

    @staticmethod
    def heading_style():
        return """
            font-size: 20px;
            color: #5d2ba8;
            font-weight: bold;
            border: none;
        """

    # -----------------------------------------------------
    # Database selection
    # -----------------------------------------------------

    def refresh_database(self):
        """Reload all months from the active database."""

        previous_month_id = self.selected_month_id

        self.month_combo.blockSignals(True)
        self.month_combo.clear()

        try:
            self.months = get_all_months()

            for month in self.months:
                cutoff = datetime.strptime(
                    month["cutoff_date"],
                    "%Y-%m-%d"
                ).date()

                display_text = (
                    f"{cutoff.strftime('%B %Y')} "
                    f"({cutoff.strftime('%d/%m/%Y')})"
                )

                self.month_combo.addItem(
                    display_text,
                    month["id"]
                )

            self.month_count_label.setText(
                f"Months stored: {len(self.months)}"
            )

            database_name = (
                "TEST DATABASE"
                if settings.DEBUG_MODE
                else "LIVE DATABASE"
            )

            self.database_label.setText(database_name)

            log_msg_bus.success(
                f"Database refreshed. {len(self.months)} payroll months found."
            )

        except Exception as error:
            log_msg_bus.critical(
                f"Failed to load database months: {error}"
            )

            self.month_combo.blockSignals(False)
            return

        finally:
            self.month_combo.blockSignals(False)

        # Restore the previous selection where possible.
        restored_index = -1

        if previous_month_id is not None:
            for index in range(self.month_combo.count()):
                if self.month_combo.itemData(index) == previous_month_id:
                    restored_index = index
                    break

        if restored_index >= 0:
            self.month_combo.setCurrentIndex(restored_index)

        elif self.month_combo.count() > 0:
            self.month_combo.setCurrentIndex(0)

        else:
            self.selected_month_id = None
            self.clear_table()
            self.month_details.setText(
                "No payroll months are currently stored."
            )
            self.delete_button.setEnabled(False)

    # -----------------------------------------------------
    # Database dump
    # -----------------------------------------------------

    def dump_database(self):
        """Export the database with one worksheet per financial year."""

        default_name = "payroll_database_dump.xlsx"

        output_path, _ = QFileDialog.getSaveFileName(
            self,
            "Dump Database",
            default_name,
            "Excel Workbook (*.xlsx)"
        )

        if not output_path:
            return

        if not output_path.lower().endswith(".xlsx"):
            output_path += ".xlsx"

        try:
            summary = dump_database_by_month(output_path)

            log_msg_bus.success(
                f"Database dump saved: {summary['path']} "
                f"({summary['month_count']} months, "
                f"{summary['record_count']} employee records)."
            )

            QMessageBox.information(
                self,
                "Database Dump Complete",
                (
                    "The database was exported successfully.\\n\\n"
                    f"Payroll months: {summary['month_count']}\\n"
                    f"Employee records: {summary['record_count']}\\n\\n"
                    f"Saved to:\\n{summary['path']}"
                )
            )

        except Exception as error:
            log_msg_bus.critical(
                f"Database dump failed: {error}"
            )

            QMessageBox.critical(
                self,
                "Database Dump Failed",
                f"Could not export the database:\\n\\n{error}"
            )

    # -----------------------------------------------------
    # Month selection
    # -----------------------------------------------------

    def month_selected(self, index):
        """Immediately load records when a month is selected."""

        if index < 0:
            return

        month_id = self.month_combo.itemData(index)

        if month_id is None:
            return

        self.selected_month_id = month_id

        month = next(
            (
                item for item in self.months
                if item["id"] == month_id
            ),
            None
        )

        if month is None:
            return

        cutoff = datetime.strptime(
            month["cutoff_date"],
            "%Y-%m-%d"
        ).date()

        self.month_details.setText(
            f"Cutoff date: {cutoff.strftime('%d %B %Y')}\n"
            f"Employee records: {month['employee_count']}"
        )

        self.load_month_records(month_id)

    def load_month_records(self, month_id):
        """Populate the read-only payroll table."""

        try:
            records = get_month_records(month_id)

            self.records_table.setRowCount(0)

            for row_number, record in enumerate(records):
                self.records_table.insertRow(row_number)

                values = [
                    record["employee_name"],
                    self.format_number(record["effective_hours"]),
                    self.format_currency(record["holiday_pay"]),
                    self.format_currency(record["normal_pay"]),
                    self.format_currency(record["expected_rate"]),
                    self.format_currency(record["total_payments"]),
                ]

                for column, value in enumerate(values):
                    item = QTableWidgetItem(str(value))

                    if column > 0:
                        item.setTextAlignment(
                            Qt.AlignmentFlag.AlignRight
                            | Qt.AlignmentFlag.AlignVCenter
                        )

                    self.records_table.setItem(
                        row_number,
                        column,
                        item
                    )

            self.record_count_label.setText(
                f"{len(records)} employee records"
            )

            self.delete_button.setEnabled(True)

            log_msg_bus.info(
                f"Loaded {len(records)} records for selected payroll month."
            )

        except Exception as error:
            self.clear_table()

            self.delete_button.setEnabled(False)

            log_msg_bus.critical(
                f"Failed to load payroll records: {error}"
            )

    # -----------------------------------------------------
    # Delete month
    # -----------------------------------------------------

    def confirm_delete(self):
        """Ask for confirmation before deleting a complete month."""

        if self.selected_month_id is None:
            return

        selected_text = self.month_combo.currentText()

        answer = QMessageBox.warning(
            self,
            "Delete Payroll Month",
            (
                f"Are you sure you want to delete:\n\n"
                f"{selected_text}\n\n"
                "This will permanently delete the payroll month "
                "and all associated employee records.\n\n"
                "A backup of the database is saved first."
            ),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self.delete_selected_month()

    def delete_selected_month(self):
        """Delete the selected month and refresh the interface."""

        month_id = self.selected_month_id

        try:
            backup_path = backup_database("before_delete")

            if backup_path:
                log_msg_bus.info(f"Database backed up: {backup_path.name}")

            cutoff_date = delete_month(month_id)

            log_msg_bus.success(
                f"Successfully deleted payroll month {cutoff_date}."
            )

            self.selected_month_id = None
            self.refresh_database()

        except Exception as error:
            log_msg_bus.critical(
                f"Failed to delete payroll month: {error}"
            )

    # -----------------------------------------------------
    # Helpers
    # -----------------------------------------------------

    def clear_table(self):
        self.records_table.setRowCount(0)
        self.record_count_label.setText(
            "No payroll records to display."
        )

    @staticmethod
    def format_number(value):
        return f"{float(value or 0):,.2f}"

    @staticmethod
    def format_currency(value):
        return f"£{float(value or 0):,.2f}"
