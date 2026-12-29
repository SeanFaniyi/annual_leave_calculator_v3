from datetime import date
from textwrap import wrap

from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView
)

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor

from .exporter import YTD_COLUMNS, ytd_row_values


class SortableItem(QTableWidgetItem):
    """Sort by the real value, so 100.0 comes after 9.0."""

    def __init__(self, text, sort_value):
        super().__init__(text)
        self.sort_value = sort_value

    def __lt__(self, other):
        try:
            return self.sort_value < other.sort_value
        except TypeError:
            # Blank cells ("-") sort before numbers and dates.
            return isinstance(self.sort_value, str)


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
            padding:4px 1px;
            border:none;
            font-size:10px;
            font-weight:bold;
        }
        """)

        layout = QVBoxLayout(self)

        title = QLabel("Year To Date")
        title.setObjectName("title")
        layout.addWidget(title)

        self.ytd_table = QTableWidget()
        self.ytd_table.setColumnCount(len(YTD_COLUMNS))
        self.ytd_table.setHorizontalHeaderLabels([
            self.header_text(index, heading)
            for index, (heading, _width) in enumerate(YTD_COLUMNS)
        ])

        self.ytd_table.verticalHeader().setVisible(False)

        # Share the width between all columns, so estimates and actual
        # figures are visible together. Small windows scroll sideways.
        header = self.ytd_table.horizontalHeader()
        header.setMinimumSectionSize(64)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        for index, width in ((0, 115), (5, 100)):
            header.setSectionResizeMode(
                index, QHeaderView.ResizeMode.Interactive
            )
            self.ytd_table.setColumnWidth(index, width)

        self.ytd_table.setAlternatingRowColors(True)
        self.ytd_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.ytd_table.setSortingEnabled(True)
        layout.addWidget(self.ytd_table)

    @staticmethod
    def header_text(index, heading):
        """Show which section a column belongs to, as in the export."""
        section = "ESTIMATE" if 5 <= index <= 9 else (
            "ACTUAL" if index >= 10 else ""
        )
        heading = heading.replace(" (hrs)", "")
        return "\n".join([section, *wrap(heading, width=10)])

    def display_results(self, employee_results):
        """Populate the preview table with YTD calculation results."""

        self.ytd_table.setSortingEnabled(False)
        self.ytd_table.setRowCount(len(employee_results))

        for row, employee in enumerate(employee_results):
            for column, value in enumerate(ytd_row_values(employee)):

                if value is None:
                    text, value = "", ""
                elif isinstance(value, (int, float)):
                    text = f"{value:.1f}"
                elif isinstance(value, date):
                    text = f"{value:%d/%m/%y}"
                else:
                    text = str(value)

                item = SortableItem(text, value)

                if column:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight
                        | Qt.AlignmentFlag.AlignVCenter
                    )

                if isinstance(value, (int, float)) and value < 0:
                    item.setForeground(QBrush(QColor("#c00000")))

                if employee["has_left"]:
                    item.setBackground(QBrush(QColor("#e7e6e6")))

                self.ytd_table.setItem(row, column, item)

        self.ytd_table.setSortingEnabled(True)
        self.ytd_table.sortItems(0)
