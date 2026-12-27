
    
  
from datetime import date

from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QPushButton,
    QComboBox,
    QDateEdit,
    QHBoxLayout,
    QVBoxLayout,
)
from PyQt6.QtCore import QDate


class PeriodPanel(QFrame):

    def __init__(self):
        super().__init__()

        self.setObjectName("card")
        self.setStyleSheet("""
        QFrame#card {
            background: white;
            border: 1px solid #dddddd;
            border-radius: 15px;
        }
        QComboBox, QDateEdit {
            padding: 8px;
            min-width: 150px;
            border: 1px solid lightgray;
        }
        QPushButton {
            background: #6d31d6;
            color: white;
            border-radius: 8px;
            padding: 10px;
            min-width: 140px;
        }
        QPushButton:disabled {
            background: #bdbdbd;
            color: #eeeeee;
        }
        """)

        layout = QVBoxLayout(self)
        top = QHBoxLayout()

        financial_year_layout = QVBoxLayout()
        financial_year_layout.addWidget(QLabel("Financial Year"))

        self.financial_year_combo = QComboBox()
        self.financial_year_combo.addItems([
            f"{year}/{year + 1}" for year in range(2023, 2040)
        ])
        financial_year_layout.addWidget(self.financial_year_combo)
        top.addLayout(financial_year_layout)

        calculate_to_layout = QVBoxLayout()
        calculate_to_layout.addWidget(QLabel("Calculate To"))

        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        calculate_to_layout.addWidget(self.end_date)
        top.addLayout(calculate_to_layout)

        top.addStretch()
        layout.addLayout(top)
        layout.addSpacing(25)

        button_row = QHBoxLayout()
        button_row.addStretch()

        self.calculate_button = QPushButton("Calculate YTD")
        self.calculate_button.setFixedWidth(200)

        self.export_button = QPushButton("Export Excel")
        self.export_button.setFixedWidth(200)
        self.export_button.setEnabled(False)
        self.export_button.setToolTip("Calculate YTD before exporting.")

        button_row.addWidget(self.calculate_button)
        button_row.addSpacing(15)
        button_row.addWidget(self.export_button)
        button_row.addStretch()
        layout.addLayout(button_row)

        # Default to the current financial year, with today's date as cutoff.
        today = date.today()
        current_fy_start_year = today.year if today.month >= 4 else today.year - 1
        self.financial_year_combo.setCurrentText(
            f"{current_fy_start_year}/{current_fy_start_year + 1}"
        )
        self.financial_year_combo.currentTextChanged.connect(
            self._update_date_range
        )
        self._update_date_range()

    def _update_date_range(self):
        """Keep the date picker inside the selected financial year."""
        start_year = int(self.financial_year_combo.currentText().split("/")[0])
        fy_start = date(start_year, 4, 1)
        fy_end = date(start_year + 1, 3, 31)

        q_start = QDate(fy_start.year, fy_start.month, fy_start.day)
        q_end = QDate(fy_end.year, fy_end.month, fy_end.day)
        self.end_date.setDateRange(q_start, q_end)

        current_date = self.end_date.date().toPyDate()
        if current_date < fy_start:
            self.end_date.setDate(q_start)
        elif current_date > fy_end:
            self.end_date.setDate(q_end)

    def get_selected_period(self):
        """Return (financial-year start year, cutoff date) from the controls."""
        financial_year_start_year = int(
            self.financial_year_combo.currentText().split("/")[0]
        )
        payroll_cutoff_date = self.end_date.date().toPyDate()
        return financial_year_start_year, payroll_cutoff_date

