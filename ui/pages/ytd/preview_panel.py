
from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView
)

from PyQt6.QtCore import Qt

class PreviewPanel(QFrame):

    def __init__(self):
        super().__init__()

        self.setStyleSheet("""
        QFrame{
            background:white;
            border:1px solid lightgray;
            border-radius:15px;
        }

        QLabel#title{
            font-size:20px;
            color:#5d2ba8;
            font-weight:bold;
            border:none;
        }

        QTableWidget{
            border:1px solid #dddddd;
            background:white;
            gridline-color:#e0e0e0;
            alternate-background-color:#f8f8f8;
        }

        QHeaderView::section{
            background-color:#5d2ba8;
            color:white;
            padding:8px;
            border:none;
            font-weight:bold;
        }
        """)

        layout = QVBoxLayout(self)

        title = QLabel("Year To Date")
        title.setObjectName("title")
        layout.addWidget(title)

        self.ytd_table = QTableWidget()
        self.ytd_table.setColumnCount(5)
        self.ytd_table.setHorizontalHeaderLabels([
            "Employee",
            "Average Hours",
            "YR Entitlement",
            "Accrued so far",
            "Holiday Taken"
        ])

        self.ytd_table.verticalHeader().setVisible(False)
        self.ytd_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.ytd_table.setAlternatingRowColors(True)
        self.ytd_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.ytd_table.setSortingEnabled(True)
        layout.addWidget(self.ytd_table)

    def display_results(self, employee_results):
        """Populate the preview table with YTD calculation results."""

        self.ytd_table.setSortingEnabled(False)
        self.ytd_table.setRowCount(len(employee_results))

        for row, employee in enumerate(employee_results):

            values = [
                employee.get("name", ""),
                employee.get("effective_average_weekly_hours", 0),
                employee.get("contractual_yearly_entitlement_hours", 0),
                employee.get("current_fy_accrued_holiday", 0),
                employee.get("estimated_holiday_taken_hours", 0)
            ]

            for column, value in enumerate(values):

                if isinstance(value, (int, float)):
                    text = f"{value:.1f}"
                else:
                    text = str(value)

                item = QTableWidgetItem(text)

                item.setFlags(
                    item.flags() & ~Qt.ItemFlag.ItemIsEditable
                )

                self.ytd_table.setItem(row, column, item)

        self.ytd_table.setSortingEnabled(True)
