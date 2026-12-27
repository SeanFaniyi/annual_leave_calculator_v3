from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView
)

from ui.signals import log_msg_bus


class PreviewPanel(QFrame):

    def __init__(self):
        super().__init__()

        self.setStyleSheet("""
        QFrame{
            background:white;
            border:1px solid lightgray;
            border-radius:15px;
        }

        QLabel{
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

        title = QLabel("Preview (Calculated Metrics)")

        self.table = QTableWidget()

        headers = [
            "Employee",
            "Expected Rate",
            "Holiday Pay",
            "Normal Pay",
            "Effective Hours",
            "Weekly Hrs",
            "Carry Over"
        ]

        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)

        self.table.verticalHeader().setVisible(False)

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        self.table.setAlternatingRowColors(True)

        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )

        self.table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        layout.addWidget(title)
        layout.addWidget(self.table)

        log_msg_bus.preview_requested.connect(
            self.update_preview
        )

    def update_preview(self, staff_dict):

        self.table.clearContents()
        self.table.setRowCount(len(staff_dict))

        for row_num, (name, employee) in enumerate(
            staff_dict.items()
        ):

            info = employee[0]

            metrics = (
                employee[2]
                if len(employee) >= 3
                else {}
            )



            values = [

                # Employee
                name,

                # Calculated Metrics
                metrics.get(
                    "expected_rate",
                    ""
                ),

                metrics.get(
                    "holiday_pay",
                    ""
                ),

                metrics.get(
                    "normal_pay",
                    ""
                ),

                metrics.get(
                    "effective_hours",
                    ""
                ),

                # Config
                info["Weekly Hours"],
                info["Carry Over"]
            ]

            for col_num, value in enumerate(
                values
            ):

                if value != value:      # NaN check
                    value = ""

                item = QTableWidgetItem(
                    str(value)
                )

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                self.table.setItem(
                    row_num,
                    col_num,
                    item
                )

        self.table.resizeRowsToContents()