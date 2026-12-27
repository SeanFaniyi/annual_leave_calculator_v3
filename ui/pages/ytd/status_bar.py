from PyQt6.QtWidgets import QFrame, QLabel, QHBoxLayout

from config import settings


class StatusBar(QFrame):

    def __init__(self):
        super().__init__()

        self.setStyleSheet("""
        QFrame{
            background:white;
            border:1px solid lightgray;
            border-radius:10px;
        }
        """)

        layout = QHBoxLayout(self)

        self.status_label = QLabel("Ready")
        layout.addWidget(self.status_label)

        layout.addStretch()

        # Same setting the calculation uses to choose its data.
        if settings.DEBUG_MODE:
            text, color, database = "● TEST DATA", "#d35400", "tests/test.db"
        else:
            text, color, database = (
                "● REAL DATA", "green", "database/payroll.db"
            )

        self.database_label = QLabel(f"Database: {database}")
        self.database_label.setStyleSheet("border:none;")
        layout.addWidget(self.database_label)

        self.mode_label = QLabel(text)
        self.mode_label.setStyleSheet(
            f"color:{color}; font-weight:bold; border:none;"
        )
        layout.addWidget(self.mode_label)
